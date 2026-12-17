import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verify_common import load_fixtures, process_by_metric, run_step_verifiers

FIX = load_fixtures(__file__)


def make_verifier(task_id):
    def verifier(answer, steps):
        f = FIX[task_id]
        want = f["stdout"].splitlines()
        got = (answer or {}).get("stdout")
        got_lines = got.splitlines() if isinstance(got, str) else []
        checks = [("stdout_exact", got_lines == want)]
        checks += [(f"line_{i}", i < len(got_lines) and got_lines[i] == line) for i, line in enumerate(want)]
        rec = {"line_count": len(want)}
        return checks, process_by_metric(steps, list(rec), rec)
    return verifier


VERIFIERS = {task_id: make_verifier(task_id) for task_id in FIX}


if __name__ == "__main__":
    run_step_verifiers(VERIFIERS)
