import sys
from pathlib import Path

import solvers

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verify_common import metric_equals, process_by_metric, run_step_verifiers

TRUTH = {name: fn() for name, fn in solvers.TRUTH.items()}


def make_verifier(truth):
    def verifier(answer, steps):
        answer = answer or {}
        checks = [(f"ans_{key}", metric_equals(answer.get(key), value)) for key, value in truth.items()]
        return checks, process_by_metric(steps, list(truth), truth)
    return verifier


VERIFIERS = {name: make_verifier(truth) for name, truth in TRUTH.items()}


if __name__ == "__main__":
    run_step_verifiers(VERIFIERS)
