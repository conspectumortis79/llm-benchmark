import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import emit, sheet_report
from sheet_tests import BUG_PROBES, TESTS_P1, TESTS_P2


def main():
    report = sheet_report(sys.argv[1], TESTS_P1 + TESTS_P2)
    probes = sheet_report(sys.argv[1], BUG_PROBES)
    report["bugs_fixed"] = [name for name, _ in BUG_PROBES if name not in probes["failures"]]
    report["bugs_total"] = len(BUG_PROBES)
    emit(report)


if __name__ == "__main__":
    main()
