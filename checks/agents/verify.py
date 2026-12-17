import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verify_common import emit, emit_failure, load_fixtures, process_by_metric, strict_equals

FIX = load_fixtures(__file__)


def load_candidate(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("candidate must be a JSON object")
    return data


def successful_calls(calls, tool):
    return [c for c in calls if c.get("tool") == tool and c.get("ok")]


def generic_checks(cand, spec):
    invalid = cand.get("invalid_calls", 1)
    tool_calls = cand.get("tool_calls", 10**9)
    rounds = cand.get("rounds", 10**9)
    return [
        ("no_invalid_calls", not isinstance(invalid, bool) and isinstance(invalid, int) and invalid == 0),
        ("within_tool_budget", isinstance(tool_calls, int) and not isinstance(tool_calls, bool) and tool_calls <= spec["max_tool_calls"]),
        ("within_round_budget", isinstance(rounds, int) and not isinstance(rounds, bool) and rounds <= spec["max_rounds"]),
        ("final_answer_present", cand.get("final_answer_present") is True),
    ]


def verify_files(cand):
    spec = FIX["a_files"]
    goal = spec["goal"]
    state = cand.get("state") or {}
    files = state.get("files") or {}
    expected = goal["expected_files"]
    manifest_path = "/sorted/manifest.json"
    manifest_ok = False
    try:
        manifest_ok = strict_equals(json.loads(files.get(manifest_path, "")), goal["manifest"])
    except (ValueError, TypeError):
        manifest_ok = False
    checks = []
    for path, content in sorted(expected.items()):
        if path == manifest_path:
            checks.append((f"file_{path}", manifest_ok))
        else:
            checks.append((f"file_{path}", files.get(path) == content))
    checks.append(("no_extra_files", set(files) == set(expected)))
    checks.append(("docs_unchanged", all(files.get(p) == c for p, c in goal["docs"].items())))
    checks.append(("manifest_correct", manifest_ok))
    calls = cand.get("calls") or []
    rec = {
        "file_count": len(files),
        "move_calls": len(successful_calls(calls, "move_file")),
        "delete_calls": len(successful_calls(calls, "delete_file")),
    }
    return checks, process_by_metric(cand.get("steps"), list(rec), rec)


def verify_records(cand):
    spec = FIX["a_records"]
    goal = spec["goal"]
    state = cand.get("state") or {}
    store = state.get("store") or {}
    contacts = store.get("contacts") or {}
    expected = goal["expected_contacts"]
    checks = [("contact_ids_exact", set(contacts) == set(expected))]
    for rid, want in sorted(expected.items()):
        checks.append((f"record_{rid}", strict_equals(contacts.get(rid), want)))
    emails = [rec.get("email") if isinstance(rec, dict) else None for rec in contacts.values()]
    checks.append(("no_duplicate_emails", all(isinstance(email, str) for email in emails) and len(emails) == len(set(emails))))
    audit = (store.get("meta") or {}).get("audit")
    checks.append(("audit_correct", strict_equals(audit, goal["audit"])))
    calls = cand.get("calls") or []
    updated_ids = {c["args"]["id"] for c in successful_calls(calls, "update_record") if c.get("args", {}).get("collection") == "contacts"}
    deleted = [c for c in successful_calls(calls, "delete_record") if c.get("args", {}).get("collection") == "contacts"]
    rec = {
        "contact_count": len(contacts),
        "updated_records": len(updated_ids),
        "delete_calls": len(deleted),
    }
    return checks, process_by_metric(cand.get("steps"), list(rec), rec)


def verify_booking(cand):
    goal = FIX["a_booking"]["goal"]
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
    spent_number = isinstance(spent, (int, float)) and not isinstance(spent, bool)
    checks.append(("optimal_cost", spent_number and strict_equals(spent, goal["optimum"])))
    checks.append(("within_budget", spent_number and spent <= goal["budget"]))
    rec = {"total_cost": spent, "bookings_count": len(bookings)}
    return checks, process_by_metric(cand.get("steps"), list(rec), rec)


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
        checks, (process_passed, process_total) = verify(task_id, load_candidate(candidate))
    except Exception as err:
        emit_failure(err)
        return
    emit(checks, process_passed, process_total)


if __name__ == "__main__":
    main()
