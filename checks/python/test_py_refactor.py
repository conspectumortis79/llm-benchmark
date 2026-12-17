import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import emit, run_tests
from invoice_tests_py import invoice_tests


def main():
    emit(run_tests(invoice_tests(), lambda fn: fn()))


if __name__ == "__main__":
    main()
