import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))


def load_candidate(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("candidate must be a JSON object")
    return data


def process_check(steps, required, recomputed):
    reported = {}
    for s in steps or []:
        if isinstance(s, dict) and "metric" in s:
            reported[s["metric"]] = s.get("value")
    ok = 0
    for key in required:
        if key in reported and str(reported[key]) == str(recomputed.get(key)):
            ok += 1
    return ok, len(required)


def successful_calls(calls, tool):
    return [c for c in calls if c.get("tool") == tool and c.get("ok")]


def generic_checks(cand, spec):
    return [
        ("no_invalid_calls", cand.get("invalid_calls", 1) == 0),
        ("within_tool_budget", cand.get("tool_calls", 10**9) <= spec["max_tool_calls"]),
        ("within_round_budget", cand.get("rounds", 10**9) <= spec["max_rounds"]),
        ("final_answer_present", bool(cand.get("final_answer_present"))),
    ]


def verify_files(cand):
    spec = FIX["a_files"]
    goal = spec["goal"]
    state = cand.get("state") or {}
    files = state.get("files") or {}
    expected = goal["expected_files"]
    checks = [(f"file_{path}", files.get(path) == content) for path, content in sorted(expected.items())]
    checks.append(("no_extra_files", set(files) == set(expected)))
    checks.append(("docs_unchanged", all(files.get(p) == c for p, c in goal["docs"].items())))
    manifest_ok = False
    try:
        manifest_ok = json.loads(files.get("/sorted/manifest.json", "")) == goal["manifest"]
    except ValueError:
        manifest_ok = False
    checks.append(("manifest_correct", manifest_ok))
    calls = cand.get("calls") or []
    rec = {
        "file_count": len(files),
        "move_calls": len(successful_calls(calls, "move_file")),
        "delete_calls": len(successful_calls(calls, "delete_file")),
    }
    return checks, process_check(cand.get("steps"), list(rec), rec)


def verify_records(cand):
    spec = FIX["a_records"]
    goal = spec["goal"]
    state = cand.get("state") or {}
    store = state.get("store") or {}
    contacts = store.get("contacts") or {}
    expected = goal["expected_contacts"]
    checks = [("contact_ids_exact", set(contacts) == set(expected))]
    for rid, want in sorted(expected.items()):
        checks.append((f"record_{rid}", contacts.get(rid) == want))
    emails = [rec.get("email") for rec in contacts.values()]
    checks.append(("no_duplicate_emails", len(emails) == len(set(emails))))
    audit = (store.get("meta") or {}).get("audit")
    checks.append(("audit_correct", audit == goal["audit"]))
    calls = cand.get("calls") or []
    updated_ids = {c["args"]["id"] for c in successful_calls(calls, "update_record") if c.get("args", {}).get("collection") == "contacts"}
    deleted = [c for c in successful_calls(calls, "delete_record") if c.get("args", {}).get("collection") == "contacts"]
    rec = {
        "contact_count": len(contacts),
        "updated_records": len(updated_ids),
        "delete_calls": len(deleted),
    }
    return checks, process_check(cand.get("steps"), list(rec), rec)


def verify_booking(cand):
    spec = FIX["a_booking"]
    goal = spec["goal"]
    state = cand.get("state") or {}
    bookings = state.get("bookings") or []
    room_by_id = {r["id"]: r for r in goal["rooms"]}
    by_meeting = {}
    for b in bookings:
        by_meeting.setdefault(b.get("meeting_id"), []).append(b)
    checks = []
    for meeting in goal["meetings"]:
        mid = meeting["id"]
        entries = by_meeting.get(mid) or []
        checks.append((f"booked_{mid}", len(entries) == 1))
        if len(entries) == 1:
            b = entries[0]
            room = room_by_id.get(b.get("room_id"))
            checks.append((f"capacity_{mid}", bool(room) and room["capacity"] >= meeting["attendees"]))
            checks.append((f"slot_{mid}", b.get("slot") == meeting["slot"]))
        else:
            checks.append((f"capacity_{mid}", False))
            checks.append((f"slot_{mid}", False))
    pairs = [(b.get("room_id"), b.get("slot")) for b in bookings]
    checks.append(("no_conflicts", len(pairs) == len(set(pairs))))
    spent = state.get("spent")
    checks.append(("optimal_cost", spent == goal["optimum"]))
    checks.append(("within_budget", isinstance(spent, (int, float)) and spent <= goal["budget"]))
    rec = {"total_cost": spent, "bookings_count": len(bookings)}
    return checks, process_check(cand.get("steps"), list(rec), rec)


VERIFIERS = {
    "a_files": verify_files,
    "a_records": verify_records,
    "a_booking": verify_booking,
}


def verify(task_id, cand):
    spec = FIX[task_id]
    checks, process = VERIFIERS[task_id](cand)
    return generic_checks(cand, spec) + checks, process


def main():
    task_id, candidate = sys.argv[1], sys.argv[2]
    try:
        cand = load_candidate(candidate)
        checks, (pok, ptot) = verify(task_id, cand)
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
