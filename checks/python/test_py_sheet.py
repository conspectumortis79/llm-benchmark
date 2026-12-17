import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import emit, sheet_report
from sheet_tests import TESTS_P1, TESTS_P2


def main():
    phase = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    emit(sheet_report(sys.argv[1], TESTS_P1 + (TESTS_P2 if phase >= 2 else [])))


if __name__ == "__main__":
    main()
