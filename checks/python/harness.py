import json
import traceback

from candidate_loader import load_candidate


def run_tests(tests, call):
    passed = 0
    failures = []
    errors = []
    for name, fn in tests:
        try:
            call(fn)
            passed += 1
        except AssertionError:
            failures.append(name)
        except Exception:
            failures.append(name)
            errors.append(f"{name}: " + traceback.format_exc(limit=2)[-300:])
    return {"passed": passed, "total": len(tests), "failures": failures, "errors": errors[:6]}


def load_sheet(path):
    return load_candidate(path).Sheet


def sheet_report(path, tests):
    try:
        load_sheet(path)
    except Exception:
        return {"passed": 0, "total": len(tests), "failures": [name for name, _ in tests], "errors": [traceback.format_exc(limit=3)[-600:]]}
    return run_tests(tests, lambda fn: fn(load_sheet(path)))


def emit(report):
    print(json.dumps(report))
