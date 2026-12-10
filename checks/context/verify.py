import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))


def load_candidate(path):
    raw = Path(path).read_text(encoding="utf-8")
    lines = raw.split("\n")
    variants = [
        raw,
        "\n".join(l for l in lines if not l.lstrip().startswith("#")),
        "\n".join(l.lstrip()[1:].lstrip() if l.lstrip().startswith("#") else l for l in lines),
    ]
    data = None
    last_err = None
    for variant in variants:
        try:
            data = json.loads(variant)
            break
        except ValueError as err:
            last_err = err
    if data is None:
        raise last_err
    if not isinstance(data, dict):
        raise ValueError("answer must be a JSON object")
    return data.get("steps") or [], data.get("answer")


def process_check(steps, required, recomputed):
    reported = {}
    for s in steps:
        if isinstance(s, dict) and "metric" in s:
            reported[s["metric"]] = s.get("value")
    ok = 0
    for key in required:
        if key in reported and str(reported[key]) == str(recomputed.get(key)):
            ok += 1
    return ok, len(required)


def norm_text(value):
    return " ".join(str(value).split())


def verify_needle(answer, steps):
    f = FIX["needle"]
    a = answer or {}
    values = a.get("values") or {}
    sources = a.get("sources") or {}
    checks = []
    for key, want in f["expected_values"].items():
        got = values.get(key)
        checks.append((f"value_{key}", isinstance(got, str) and norm_text(got) == want))
    for key, want in f["expected_sources"].items():
        checks.append((f"source_{key}", sources.get(key) == want))
    rec = {
        "entry_count": f["entry_count"],
        "values_found": sum(1 for v in values.values() if isinstance(v, str) and v.strip()),
        "sources_found": sum(1 for v in sources.values() if isinstance(v, str) and v.strip()),
    }
    return checks, process_check(steps, list(rec), rec)


def verify_crossref(answer, steps):
    f = FIX["crossref"]
    exp = f["expected"]
    a = answer or {}
    checks = []
    got_total = a.get("unpaid_emea_total")
    checks.append(("unpaid_emea_total", isinstance(got_total, (int, float)) and round(float(got_total), 2) == exp["unpaid_emea_total"]))
    got_ids = a.get("unpaid_emea_invoices")
    ids_ok = isinstance(got_ids, list) and sorted(got_ids) == exp["unpaid_emea_invoices"]
    checks.append(("unpaid_emea_invoices", ids_ok))
    checks.append(("top_payer", norm_text(a.get("top_payer") or "") == exp["top_payer"]))
    checks.append(("apac_overdue_projects", a.get("apac_overdue_projects") == exp["apac_overdue_projects"]))
    got_proj = a.get("project_paid_total")
    checks.append(("project_paid_total", isinstance(got_proj, (int, float)) and round(float(got_proj), 2) == exp["project_paid_total"]))
    checks.append(("customers_without_projects", a.get("customers_without_projects") == exp["customers_without_projects"]))
    amounts = f["invoice_amounts"]
    submitted = got_ids if isinstance(got_ids, list) else []
    recomputed_sum = round(sum(amounts.get(i, 0) for i in submitted), 2)
    rec = {
        "customer_count": f["counts"]["customers"],
        "invoice_count": f["counts"]["invoices"],
        "unpaid_emea_count": len(submitted),
        "unpaid_emea_sum": recomputed_sum,
    }
    return checks, process_check(steps, list(rec), rec)


def values_equal(got, want):
    if isinstance(want, int):
        return isinstance(got, int) and not isinstance(got, bool) and got == want
    if isinstance(want, str):
        return isinstance(got, str) and got == want
    if want is None:
        return got is None
    return got == want


def verify_statetrack(answer, steps):
    f = FIX["statetrack"]
    a = answer or {}
    final = a.get("final") or {}
    checkpoints = a.get("checkpoints") or {}
    checks = []
    for key, want in f["expected_final"].items():
        checks.append((f"final_{key}", values_equal(final.get(key), want)))
    for cp, vals in f["expected_checkpoints"].items():
        got_cp = checkpoints.get(cp) or {}
        for key, want in vals.items():
            checks.append((f"cp{cp}_{key}", values_equal(got_cp.get(key), want)))
    final_numeric_sum = sum(v for v in final.values() if isinstance(v, int) and not isinstance(v, bool))
    checkpoint_numeric_sum = 0
    for vals in checkpoints.values():
        if isinstance(vals, dict):
            checkpoint_numeric_sum += sum(v for v in vals.values() if isinstance(v, int) and not isinstance(v, bool))
    rec = {
        "ops_total": f["op_count"],
        "final_numeric_sum": final_numeric_sum,
        "checkpoint_numeric_sum": checkpoint_numeric_sum,
    }
    return checks, process_check(steps, list(rec), rec)


VERIFIERS = {
    "c_needle": verify_needle,
    "c_crossref": verify_crossref,
    "c_statetrack": verify_statetrack,
}


def main():
    task_id, candidate = sys.argv[1], sys.argv[2]
    try:
        steps, answer = load_candidate(candidate)
        checks, (pok, ptot) = VERIFIERS[task_id](answer, steps)
    except Exception as err:
        print(json.dumps({"passed": 0, "total": 1, "failures": ["parse"], "errors": [str(err)[:300]], "process_passed": 0, "process_total": 1}))
        return
    failures = [name for name, ok in checks if not ok]
    print(json.dumps({
        "passed": sum(1 for _, ok in checks if ok),
        "total": len(checks),
        "failures": failures,
        "errors": [],
        "process_passed": pok,
        "process_total": ptot,
    }))


if __name__ == "__main__":
    main()
