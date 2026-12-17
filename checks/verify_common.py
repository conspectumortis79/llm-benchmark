import json
import math
import re
import sys
from pathlib import Path

PARSE_FAILURE = "json_answer"
FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)
TRAILING_COMMA = re.compile(r",\s*([}\]])")


def squash(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def load_fixtures(script):
    return json.loads((Path(script).resolve().parent / "fixtures.json").read_text(encoding="utf-8"))


def write_fixture_files(out_dir, fixtures, references):
    for name, data in (("fixtures.json", fixtures), ("reference_answers.json", references)):
        (Path(out_dir) / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def without_hash_lines(text):
    return "\n".join(line for line in text.split("\n") if not line.lstrip().startswith("#"))


def unprefixed_hash_lines(text):
    return "\n".join(line.lstrip()[1:].lstrip() if line.lstrip().startswith("#") else line for line in text.split("\n"))


def without_comments(text):
    return re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", text), flags=re.S)


def json_variants(raw):
    fence = FENCE.search(raw)
    bases = [raw, fence.group(1).strip()] if fence else [raw]
    for base in bases:
        yield base
        yield without_hash_lines(base)
        yield unprefixed_hash_lines(base)
        yield TRAILING_COMMA.sub(r"\1", base)
        yield TRAILING_COMMA.sub(r"\1", without_comments(base))


def load_candidate(path):
    raw = Path(path).read_text(encoding="utf-8").strip()
    first_error = None
    for variant in json_variants(raw):
        try:
            data = json.loads(variant)
        except ValueError as err:
            first_error = first_error or err
            continue
        if not isinstance(data, dict):
            raise ValueError("answer must be a JSON object")
        return data
    raise first_error


def metric_equals(reported, expected):
    if isinstance(reported, bool) or isinstance(expected, bool):
        return isinstance(reported, bool) and isinstance(expected, bool) and reported is expected
    if isinstance(reported, (int, float)) and isinstance(expected, (int, float)):
        return math.isclose(float(reported), float(expected), rel_tol=1e-9, abs_tol=1e-9)
    return type(reported) is type(expected) and reported == expected


def strict_equals(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left is right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(strict_equals(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(strict_equals(a, b) for a, b in zip(left, right))
    return left == right


def process_by_metric(steps, required, recomputed):
    reported = {s["metric"]: s.get("value") for s in steps or [] if isinstance(s, dict) and "metric" in s}
    ok = sum(1 for key in required if key in reported and metric_equals(reported[key], recomputed.get(key)))
    return ok, len(required)


def emit(checks, process_passed, process_total, process_checks=None, errors=None):
    print(json.dumps({
        "passed": sum(1 for _, ok in checks if ok),
        "total": len(checks),
        "failures": [name for name, ok in checks if not ok],
        "errors": errors or [],
        "checks": [{"name": name, "ok": bool(ok)} for name, ok in checks],
        "process_passed": process_passed,
        "process_total": process_total,
        "process_checks": process_checks or [],
    }))


def emit_failure(error):
    emit([(PARSE_FAILURE, False)], 0, 1, errors=[str(error)[:300] or type(error).__name__])


def run_step_verifiers(verifiers):
    task_id, path = sys.argv[1], sys.argv[2]
    try:
        data = load_candidate(path)
        answer = data.get("answer")
        if answer is not None and not isinstance(answer, dict):
            raise ValueError("answer must be a JSON object")
        checks, (process_passed, process_total) = verifiers[task_id](answer, data.get("steps") or [])
    except Exception as err:
        emit_failure(err)
        return
    emit(checks, process_passed, process_total)


def run_fixture_verifiers(verifiers, fixtures):
    task_id, path = sys.argv[1], sys.argv[2]
    try:
        data = load_candidate(path)
        answer = data.get("answer")
        if not isinstance(answer, dict):
            raise ValueError("answer must be a JSON object")
        checks, process = verifiers[task_id](fixtures[task_id], answer)
        reported = {s.get("metric"): s.get("value") for s in data.get("steps") or [] if isinstance(s, dict)}
    except Exception as err:
        emit_failure(err)
        return
    process_checks = [{"name": name, "ok": metric_equals(reported.get(name), actual), "reported": reported.get(name), "actual": actual} for name, actual in process]
    emit(checks, sum(1 for check in process_checks if check["ok"]), len(process_checks), process_checks)
