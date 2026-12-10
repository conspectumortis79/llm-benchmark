import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from invoice_tests_py import invoice_tests


def main():
    passed = 0
    failures = []
    errors = []
    for name, fn in invoice_tests():
        try:
            fn()
            passed += 1
        except AssertionError:
            failures.append(name)
        except Exception:
            failures.append(name)
            errors.append(f"{name}: " + traceback.format_exc(limit=2)[-300:])
    print(json.dumps({"passed": passed, "total": len(invoice_tests()), "failures": failures, "errors": errors[:6]}))


if __name__ == "__main__":
    main()