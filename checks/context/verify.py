import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verify_common import load_fixtures, process_by_metric, run_step_verifiers, squash, strict_equals

FIX = load_fixtures(__file__)


def verify_needle(answer, steps):
    f = FIX["needle"]
    a = answer or {}
    values = a.get("values") or {}
    sources = a.get("sources") or {}
    checks = []
    for key, want in f["expected_values"].items():
        got = values.get(key)
        checks.append((f"value_{key}", isinstance(got, str) and squash(got) == want))
    for key, want in f["expected_sources"].items():
        checks.append((f"source_{key}", sources.get(key) == want))
    rec = {
        "entry_count": f["entry_count"],
        "values_found": sum(1 for v in values.values() if isinstance(v, str) and v.strip()),
        "sources_found": sum(1 for v in sources.values() if isinstance(v, str) and v.strip()),
    }
    return checks, process_by_metric(steps, list(rec), rec)


def verify_crossref(answer, steps):
    f = FIX["crossref"]
    exp = f["expected"]
    a = answer or {}
    checks = []
    got_total = a.get("unpaid_emea_total")
    checks.append(("unpaid_emea_total", isinstance(got_total, (int, float)) and not isinstance(got_total, bool) and round(float(got_total), 2) == exp["unpaid_emea_total"]))
    got_ids = a.get("unpaid_emea_invoices")
    ids_ok = isinstance(got_ids, list) and all(isinstance(item, str) for item in got_ids) and sorted(got_ids) == exp["unpaid_emea_invoices"]
    checks.append(("unpaid_emea_invoices", ids_ok))
    checks.append(("top_payer", squash(a.get("top_payer") or "") == exp["top_payer"]))
    checks.append(("apac_overdue_projects", strict_equals(a.get("apac_overdue_projects"), exp["apac_overdue_projects"])))
    got_proj = a.get("project_paid_total")
    checks.append(("project_paid_total", isinstance(got_proj, (int, float)) and not isinstance(got_proj, bool) and round(float(got_proj), 2) == exp["project_paid_total"]))
    checks.append(("customers_without_projects", strict_equals(a.get("customers_without_projects"), exp["customers_without_projects"])))
    amounts = f["invoice_amounts"]
    submitted = got_ids if isinstance(got_ids, list) and all(isinstance(item, str) for item in got_ids) else []
    recomputed_sum = round(sum(amounts.get(i, 0) for i in submitted), 2)
    rec = {
        "customer_count": f["counts"]["customers"],
        "invoice_count": f["counts"]["invoices"],
        "unpaid_emea_count": len(submitted),
        "unpaid_emea_sum": recomputed_sum,
    }
    return checks, process_by_metric(steps, list(rec), rec)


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
    final = a.get("final")
    final = final if isinstance(final, dict) else {}
    checkpoints = a.get("checkpoints")
    checkpoints = checkpoints if isinstance(checkpoints, dict) else {}
    checks = []
    for key, want in f["expected_final"].items():
        checks.append((f"final_{key}", key in final and values_equal(final.get(key), want)))
    for cp, vals in f["expected_checkpoints"].items():
        got_cp = checkpoints.get(cp)
        got_cp = got_cp if isinstance(got_cp, dict) else {}
        for key, want in vals.items():
            checks.append((f"cp{cp}_{key}", key in got_cp and values_equal(got_cp.get(key), want)))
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
    return checks, process_by_metric(steps, list(rec), rec)


VERIFIERS = {
    "c_needle": verify_needle,
    "c_crossref": verify_crossref,
    "c_statetrack": verify_statetrack,
}


if __name__ == "__main__":
    run_step_verifiers(VERIFIERS)
