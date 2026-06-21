from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
import asyncio
import json
import math
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

app = FastAPI(title="map2pddlplus")

_HERE = Path(__file__).parent
BASE_DIR = _HERE.parent

_VENV_PYTHON = BASE_DIR.parent / "osmx" / ".venv" / "bin" / "python3"
PIPELINE_PYTHON = str(_VENV_PYTHON) if _VENV_PYTHON.exists() else sys.executable

templates = Jinja2Templates(directory=str(_HERE / "templates"))

DATA_DIR   = BASE_DIR / "data"
RUNS_DIR   = DATA_DIR / "runs"
PDDL_DIR   = BASE_DIR / "pddl"
SCRIPTS_DIR = BASE_DIR / "scripts"

jobs: dict[str, dict] = {}


def _area_km2(bbox: dict) -> float:
    R = 6371.0
    s, w, n, e = bbox["south"], bbox["west"], bbox["north"], bbox["east"]
    mid = math.radians((s + n) / 2)
    return abs(R * math.radians(e - w) * math.cos(mid) * R * math.radians(n - s))


# ── ROUTES ────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/pddl/domain")
async def get_domain():
    path = PDDL_DIR / "domain" / "domain.pddl"
    if not path.exists():
        return JSONResponse({"content": None, "error": "File non trovato"})
    return JSONResponse({"content": path.read_text(encoding="utf-8")})


@app.get("/runs")
async def list_runs():
    if not RUNS_DIR.exists():
        return JSONResponse({"runs": []})
    runs = []
    for d in sorted(RUNS_DIR.iterdir(), reverse=True):
        info_path = d / "run_info.json"
        if info_path.exists():
            try:
                runs.append(json.loads(info_path.read_text()))
            except Exception:
                pass
    return JSONResponse({"runs": runs})


@app.get("/runs/{run_id}/image")
async def get_run_image(run_id: str):
    run_dir = RUNS_DIR / run_id
    for name in ("map.png", "map_full.png", "current.png"):
        p = run_dir / name
        if p.exists():
            return FileResponse(p, media_type="image/png")
    return JSONResponse({"error": "Immagine non trovata"}, status_code=404)


@app.delete("/runs/{run_id}")
async def delete_run(run_id: str):
    import shutil, re
    if not re.fullmatch(r'[\w]+', run_id):
        return JSONResponse({"error": "run_id non valido"}, status_code=400)
    run_dir = RUNS_DIR / run_id
    if not run_dir.exists():
        return JSONResponse({"error": "Run non trovata"}, status_code=404)
    shutil.rmtree(run_dir)
    return JSONResponse({"ok": True})


@app.get("/runs/{run_id}/pddl/{file_type}")
async def get_run_pddl(run_id: str, file_type: str):
    if file_type == "domain":
        path = PDDL_DIR / "domain" / "domain.pddl"
    elif file_type == "problem":
        path = RUNS_DIR / run_id / "problem.pddl"
    else:
        return JSONResponse({"error": "tipo sconosciuto"}, status_code=404)
    if not path.exists():
        return JSONResponse({"content": None, "error": "File non trovato"})
    return JSONResponse({"content": path.read_text(encoding="utf-8")})


@app.post("/generate")
async def generate(request: Request):
    body = await request.json()
    bbox = body.get("bbox")
    simplify_delta = int(body.get("simplify_delta", 0))
    job_id = str(uuid.uuid4())[:8]
    jobs[job_id] = {"logs": [], "done": False, "error": False, "run_id": None}
    asyncio.create_task(run_pipeline(job_id, bbox, simplify_delta))
    return JSONResponse({"job_id": job_id})


@app.get("/stream/{job_id}")
async def stream_logs(job_id: str):
    async def gen():
        idx = 0
        while True:
            job = jobs.get(job_id)
            if job is None:
                yield f"data: {json.dumps({'error': 'job not found'})}\n\n"
                break
            while idx < len(job["logs"]):
                yield f"data: {json.dumps({'line': job['logs'][idx]})}\n\n"
                idx += 1
            if job["done"]:
                yield f"data: {json.dumps({'done': True, 'error': job['error'], 'run_id': job['run_id']})}\n\n"
                break
            await asyncio.sleep(0.15)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── PIPELINE ──────────────────────────────────────────────────────

async def _log(job_id: str, line: str) -> None:
    jobs[job_id]["logs"].append(line)


async def _run_proc(job_id: str, cmd: list[str]) -> None:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
    )
    assert proc.stdout
    while True:
        raw = await proc.stdout.readline()
        if not raw:
            break
        await _log(job_id, raw.decode(errors="replace").rstrip())
    await proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"Process exited {proc.returncode}: {cmd[0]}")


async def run_pipeline(job_id: str, bbox: dict, simplify_delta: int = 0) -> None:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    try:
        bbox_str = f"{bbox['south']},{bbox['west']},{bbox['north']},{bbox['east']}"

        await _log(job_id, "=== Step 1/2: Download OSM e generazione SUMO XML ===")
        cmd1 = [
            PIPELINE_PYTHON, "-u",
            str(SCRIPTS_DIR / "01_osm_to_sumo" / "generate_map.py"),
            "--bbox", bbox_str,
            "--output-dir", str(run_dir),
        ]
        if simplify_delta > 0:
            cmd1 += ["--simplify-delta", str(simplify_delta)]
        await _run_proc(job_id, cmd1)

        await _log(job_id, "")
        await _log(job_id, "=== Step 2/2: Generazione PDDL problem ===")

        nod_xml   = run_dir / "current.nod.xml"
        graphml   = run_dir / "mappa_arricchita.graphml"
        problem_out = run_dir / "problem.pddl"

        cmd2 = [
            PIPELINE_PYTHON, "-u",
            str(SCRIPTS_DIR / "02_sumo_to_pddl" / "xml_to_pddl.py"),
            str(nod_xml),
            "--output", str(problem_out),
        ]
        if graphml.exists():
            cmd2 += ["--graphml", str(graphml)]

        await _run_proc(job_id, cmd2)

        # Save run metadata
        has_img = any((run_dir / n).exists() for n in ("map.png", "map_full.png", "current.png"))
        info = {
            "id":        run_id,
            "timestamp": datetime.now().isoformat(),
            "bbox":      bbox,
            "area_km2":  round(_area_km2(bbox), 2),
            "has_image": has_img,
        }
        (run_dir / "run_info.json").write_text(json.dumps(info, indent=2))

        await _log(job_id, "")
        await _log(job_id, "✓ Generazione completata!")
        jobs[job_id]["done"]   = True
        jobs[job_id]["run_id"] = run_id

    except Exception as exc:
        await _log(job_id, f"\n✗ Errore: {exc}")
        jobs[job_id]["error"] = True
        jobs[job_id]["done"]  = True
