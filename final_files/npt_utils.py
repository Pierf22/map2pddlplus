import re

_NUMERIC_RE = re.compile(r"\(([^()]+)\)=(-?[\d.]+(?:[eE]-?\d+)?)\b")


def parse_npt_final_numeric(npt_path: str) -> dict[str, float]:
    """Return {fluent_key: value} from the LAST numeric-fluent line of an
    ENHSP `-pt` trace file. Numeric-fluent lines and boolean-predicate lines
    alternate (one line each per state snapshot); a line is "numeric" if it
    contains at least one `(...)=<number>` match. Boolean lines look like
    `(done o1)=false` and never match _NUMERIC_RE since "false"/"true" are
    not numbers, so they're skipped automatically.
    """
    last_matches = None
    with open(npt_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            matches = _NUMERIC_RE.findall(line)
            if matches:
                last_matches = matches
    if last_matches is None:
        raise ValueError(f"No numeric fluent line found in {npt_path}")
    return {k: float(v) for k, v in last_matches}


def raw_final_numeric_line(npt_path: str) -> str:
    """Return the LAST numeric-fluent line exactly as ENHSP wrote it, no
    reformatting (same line parse_npt_final_numeric reads, kept verbatim)."""
    last_line = None
    with open(npt_path) as f:
        for line in f:
            line = line.strip()
            if line and _NUMERIC_RE.search(line):
                last_line = line
    if last_line is None:
        raise ValueError(f"No numeric fluent line found in {npt_path}")
    return last_line
