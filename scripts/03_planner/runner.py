import argparse
import subprocess
import sys
import os
import re

_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
ENHSP_JAR = os.path.join(_ROOT, "tools", "enhsp-20.jar")
LPG_BIN = os.path.join(_ROOT, "tools", "LPG-td-1.4", "lpg-td")


def parse_args():
    parser = argparse.ArgumentParser(
        add_help=False,
        description="Run ENHSP (PDDL/PDDL+) or LPG-td (PDDL 2.1) planner.",
        epilog=(
            "Extra options are passed directly to the planner.\n"
            "  ENHSP:  python runner.py domain.pddl problem.pddl -h hadd -anytime\n"
            "  LPG-td: python runner.py domain.pddl problem.pddl --lpg -n 3"
        ),
    )
    parser.add_argument("domain", help="Path to the PDDL domain file")
    parser.add_argument("problem", help="Path to the PDDL problem file")
    parser.add_argument("--lpg", action="store_true", help="Use LPG-td (PDDL 2.1 durative actions)")
    parser.add_argument("--help", action="help", help="Show this help message and exit")
    args, extra = parser.parse_known_args()
    args.extra = extra
    return args


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()

    for path, label in [(args.domain, "domain"), (args.problem, "problem")]:
        if not os.path.isfile(path):
            print(f"Error: {label} file not found: {path}")
            sys.exit(1)

    if args.lpg:
        if not os.path.isfile(LPG_BIN):
            print(f"Error: LPG-td binary not found at {LPG_BIN}")
            sys.exit(1)
    elif not os.path.isfile(ENHSP_JAR):
        print(f"Error: ENHSP jar not found at {ENHSP_JAR}")
        sys.exit(1)

    domain = os.path.abspath(args.domain)
    problem = os.path.abspath(args.problem)

    if args.lpg:
        cmd = [LPG_BIN, "-o", domain, "-f", problem, "-n", "1", "-noout"] + args.extra
        print(f"Domain:  {args.domain}")
        print(f"Problem: {args.problem}")
        print(f"Planner: LPG-td  extra={args.extra}\n")
    else:
        # blcost è l'unica euristica che funziona con PDDL+ con attese obbligatorie
        # (hadd si blocca quando h rimane costante durante le attese al semaforo/passaggio)
        base_enhsp = ["-s", "gbfs", "-h", "blcost", "-d", "1"]
        cmd = ["java", "-jar", ENHSP_JAR, "-o", domain, "-f", problem, "-onlyplan"] + base_enhsp + args.extra
        print(f"Domain:  {args.domain}")
        print(f"Problem: {args.problem}")
        print(f"Planner: ENHSP  extra={args.extra}\n")

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = []
    for line in proc.stdout:
        print(line, end="", flush=True)
        lines.append(line.rstrip())
    proc.wait()

    actions = []
    for line in lines:
        stripped = line.strip()
        if re.match(r"^\d+[\d.]*:\s*\(", stripped) or (not args.lpg and re.match(r"^\(", stripped)):
            if args.lpg:
                stripped = re.sub(r'\s*\[D:[^]]+\]$', '', stripped)
            actions.append(stripped)

    if actions:
        print("\n=== PLAN ===")
        for i, raw in enumerate(actions, 1):
            m = re.match(r"^([\d.]+):\s*(\(.*\))", raw)
            if m:
                t, action = m.group(1), m.group(2)
                print(f"  Step {i:2} [t={t}]: {action}")
            else:
                print(f"  Step {i:2}: {raw}")
        print("============")
        print(f"Total steps: {len(actions)}")
    else:
        print("\nNo plan found.")
        sys.exit(1)


if __name__ == "__main__":
    main()
