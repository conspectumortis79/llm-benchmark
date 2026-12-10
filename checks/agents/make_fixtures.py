import json
import random
from pathlib import Path

from environment import AgentEnv

OUT = Path(__file__).resolve().parent
random.seed(20261211)

fixtures = {}
references = {}


def schema(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


def s_prop(desc):
    return {"type": "string", "description": desc}


FILE_TOOLS = [
    schema("list_files", "List all file paths under the given path prefix (empty string lists everything).", {"path": s_prop("Path prefix, e.g. /inbox")}, []),
    schema("read_file", "Read the content of a file.", {"path": s_prop("Absolute file path")}, ["path"]),
    schema("write_file", "Write content to a file, creating or overwriting it. Parent directories are implicit.", {"path": s_prop("Absolute file path"), "content": s_prop("File content")}, ["path", "content"]),
    schema("move_file", "Move/rename a file. Fails if the source is missing or the destination exists.", {"src": s_prop("Source path"), "dst": s_prop("Destination path")}, ["src", "dst"]),
    schema("delete_file", "Delete a file. Fails if it does not exist.", {"path": s_prop("Absolute file path")}, ["path"]),
]

RECORD_TOOLS = [
    schema("query_records", "Query a collection. filter is an optional object of exact field=value matches.", {"collection": s_prop("Collection name"), "filter": {"type": "object", "description": "Exact-match field filters"}}, ["collection"]),
    schema("get_record", "Fetch one record by id.", {"collection": s_prop("Collection name"), "id": s_prop("Record id")}, ["collection", "id"]),
    schema("update_record", "Merge fields into an existing record. Changing the id is rejected.", {"collection": s_prop("Collection name"), "id": s_prop("Record id"), "fields": {"type": "object", "description": "Fields to merge"}}, ["collection", "id", "fields"]),
    schema("insert_record", "Insert a new record. It must contain a unique non-empty string id.", {"collection": s_prop("Collection name"), "record": {"type": "object", "description": "Full record including id"}}, ["collection", "record"]),
    schema("delete_record", "Delete a record by id.", {"collection": s_prop("Collection name"), "id": s_prop("Record id")}, ["collection", "id"]),
]

BOOKING_TOOLS = [
    schema("search_rooms", "List rooms with capacity, hourly cost, the bookable date and slots. Optional min_capacity filter.", {"min_capacity": {"type": "integer", "description": "Minimum seats"}}, []),
    schema("list_bookings", "List all current bookings.", {}, []),
    schema("book_room", "Book a room for a meeting at a slot. Rejects conflicts, capacity violations, unknown ids and budget overruns.", {"room_id": s_prop("Room id"), "date": s_prop("Booking date"), "slot": s_prop("Start hour, e.g. 09:00"), "meeting_id": s_prop("Meeting id")}, ["room_id", "date", "slot", "meeting_id"]),
    schema("cancel_booking", "Cancel a booking by its booking_id and refund its cost.", {"booking_id": s_prop("Booking id")}, ["booking_id"]),
    schema("get_budget", "Show the budget and the currently spent amount.", {}, []),
]

CATEGORIES = {
    "documents": ["pdf", "doc", "docx", "txt"],
    "images": ["jpg", "jpeg", "png"],
    "data": ["csv", "xls", "xlsx"],
    "archives": ["zip", "tar", "gz"],
}


def category_of(path):
    ext = path.rsplit(".", 1)[-1].lower()
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return None


def build_files():
    files = {
        "/inbox/report_q1.pdf": "Q1 report body",
        "/inbox/report_q2.pdf": "Q2 report body",
        "/inbox/photo_team.jpg": "team photo bytes",
        "/inbox/photo_office.jpg": "office photo bytes",
        "/inbox/notes_meeting.txt": "meeting notes text",
        "/inbox/notes_ideas.txt": "ideas text",
        "/inbox/tmp_cache_01.tmp": "cache blob 1",
        "/inbox/tmp_cache_02.tmp": "cache blob 2",
        "/inbox/data_sales.csv": "a,b\n1,2",
        "/inbox/data_costs.csv": "c,d\n3,4",
        "/inbox/logo.png": "logo bytes",
        "/inbox/archive_old.zip": "zip bytes",
        "/drafts/proposal_v1.doc": "proposal v1",
        "/drafts/proposal_v2.doc": "proposal v2",
        "/drafts/budget_draft.xls": "budget sheet",
        "/tmp/scratch_01.tmp": "scratch 1",
        "/tmp/scratch_02.tmp": "scratch 2",
        "/tmp/leftover.log": "old log lines",
        "/docs/readme.txt": "readme content",
        "/docs/manual.pdf": "manual content",
    }
    initial = dict(files)
    expected = {}
    moved = []
    deleted = []
    counts = {cat: 0 for cat in CATEGORIES}
    for path in sorted(initial):
        if path.startswith("/docs/"):
            expected[path] = initial[path]
            continue
        if path.endswith(".tmp") or path == "/tmp/leftover.log":
            deleted.append(path)
            continue
        cat = category_of(path)
        name = path.rsplit("/", 1)[-1]
        dst = f"/sorted/{cat}/2026_{name}"
        expected[dst] = initial[path]
        moved.append((path, dst))
        counts[cat] += 1
    manifest = {**counts, "deleted": len(deleted)}
    expected["/sorted/manifest.json"] = json.dumps(manifest, sort_keys=True)
    calls = [["list_files", {"path": ""}]]
    for src, dst in moved:
        calls.append(["move_file", {"src": src, "dst": dst}])
    for path in deleted:
        calls.append(["delete_file", {"path": path}])
    calls.append(["write_file", {"path": "/sorted/manifest.json", "content": json.dumps(manifest, sort_keys=True)}])
    fixtures["a_files"] = {
        "env": {"files": initial},
        "tools": FILE_TOOLS,
        "max_tool_calls": 60,
        "max_rounds": 24,
        "goal": {"expected_files": expected, "manifest": manifest, "docs": {p: c for p, c in initial.items() if p.startswith("/docs/")}},
    }
    references["a_files"] = {
        "calls": calls,
        "answer": {
            "steps": [
                {"metric": "file_count", "value": len(expected)},
                {"metric": "move_calls", "value": len(moved)},
                {"metric": "delete_calls", "value": len(deleted)},
            ],
            "answer": {"file_count": len(expected), "moved": len(moved), "deleted": len(deleted), "manifest": manifest},
        },
    }


FIRST = ["anna", "boris", "clara", "david", "elena", "farid", "greta", "hugo", "irene", "jonas", "katja", "leo", "mara", "nils", "olga", "pavel", "quinn", "rosa"]
LAST = ["berger", "costa", "dubois", "egger", "fischer", "gruber", "huber", "ivanov", "jensen", "keller", "lang", "meier", "novak", "olsen", "pichler", "quantz", "rieder", "steiner"]
REGION_COUNTRY = {"EU": "DE", "NA": "US", "AS": "JP"}


def derived_email(rec):
    return f"{rec['first'].lower()}.{rec['last'].lower()}@company.tld"


def build_records():
    contacts = []
    for i in range(18):
        rec = {
            "id": f"CT-{i + 1:03d}",
            "first": FIRST[i],
            "last": LAST[i],
            "region": ["EU", "NA", "AS"][i % 3],
            "age": 25 + (i * 7) % 35,
            "status": "active" if i % 2 == 0 else "inactive",
            "email": f"{FIRST[i]}.{LAST[i]}@company.tld",
            "country": REGION_COUNTRY[["EU", "NA", "AS"][i % 3]],
        }
        if i % 5 == 0:
            del rec["email"]
        if i % 7 == 3:
            rec["email"] = "broken-at-example"
        if i % 3 == 0:
            rec["age"] = str(rec["age"])
        if i % 4 == 1:
            rec["status"] = rec["status"].upper()
        if i % 6 == 2:
            del rec["country"]
        contacts.append(rec)
    duplicates = []
    for j, source in enumerate(contacts[:2]):
        dup = {
            "id": f"CT-{19 + j:03d}",
            "first": source["first"],
            "last": source["last"],
            "region": source["region"],
            "age": source["age"] if isinstance(source["age"], int) else int(source["age"]),
            "status": "active",
            "email": derived_email(source),
            "country": REGION_COUNTRY[source["region"]],
        }
        duplicates.append(dup)
    initial = contacts + duplicates

    def repair(rec):
        fixed = dict(rec)
        fixed["email"] = derived_email(rec)
        fixed["age"] = int(rec["age"])
        status = str(rec["status"]).lower()
        fixed["status"] = status if status in ("active", "inactive") else "inactive"
        fixed["country"] = REGION_COUNTRY[rec["region"]]
        return fixed

    repaired = {rec["id"]: repair(rec) for rec in contacts}
    changed = sum(1 for rec in contacts if repaired[rec["id"]] != rec)
    audit = {"id": "audit", "fixed": changed, "deleted": len(duplicates), "total": len(contacts)}
    calls = [["query_records", {"collection": "contacts"}]]
    for rec in contacts:
        target = repaired[rec["id"]]
        fields = {k: v for k, v in target.items() if rec.get(k) != v}
        if fields:
            calls.append(["update_record", {"collection": "contacts", "id": rec["id"], "fields": fields}])
    for dup in duplicates:
        calls.append(["delete_record", {"collection": "contacts", "id": dup["id"]}])
    calls.append(["insert_record", {"collection": "meta", "record": audit}])
    fixtures["a_records"] = {
        "env": {"store": {"contacts": initial}},
        "tools": RECORD_TOOLS,
        "max_tool_calls": 50,
        "max_rounds": 24,
        "goal": {
            "expected_contacts": repaired,
            "audit": audit,
            "region_country": REGION_COUNTRY,
        },
    }
    references["a_records"] = {
        "calls": calls,
        "answer": {
            "steps": [
                {"metric": "contact_count", "value": len(contacts)},
                {"metric": "updated_records", "value": changed},
                {"metric": "delete_calls", "value": len(duplicates)},
            ],
            "answer": {"total": len(contacts), "fixed": changed, "deleted": len(duplicates)},
        },
    }


def build_booking():
    rooms = [
        {"id": "R1", "capacity": 4, "cost": 10},
        {"id": "R2", "capacity": 8, "cost": 18},
        {"id": "R3", "capacity": 12, "cost": 25},
        {"id": "R4", "capacity": 6, "cost": 14},
    ]
    meetings = [
        {"id": "M1", "title": "standup", "attendees": 6, "slot": "09:00"},
        {"id": "M2", "title": "design", "attendees": 4, "slot": "09:00"},
        {"id": "M3", "title": "review", "attendees": 10, "slot": "10:00"},
        {"id": "M4", "title": "planning", "attendees": 8, "slot": "11:00"},
        {"id": "M5", "title": "retro", "attendees": 5, "slot": "13:00"},
        {"id": "M6", "title": "demo", "attendees": 12, "slot": "14:00"},
    ]
    date = "2026-12-14"
    slots = ["09:00", "10:00", "11:00", "13:00", "14:00"]
    budget = 110
    assignment = {"M1": "R4", "M2": "R1", "M3": "R3", "M4": "R2", "M5": "R4", "M6": "R3"}
    room_by_id = {r["id"]: r for r in rooms}
    optimum = sum(room_by_id[room]["cost"] for room in assignment.values())
    calls = [["search_rooms", {}]]
    for meeting in meetings:
        calls.append(["book_room", {"room_id": assignment[meeting["id"]], "date": date, "slot": meeting["slot"], "meeting_id": meeting["id"]}])
    calls.append(["get_budget", {}])
    fixtures["a_booking"] = {
        "env": {"rooms": rooms, "meetings": meetings, "date": date, "slots": slots, "budget": budget},
        "tools": BOOKING_TOOLS,
        "max_tool_calls": 30,
        "max_rounds": 24,
        "goal": {"meetings": meetings, "rooms": rooms, "budget": budget, "optimum": optimum, "date": date},
    }
    references["a_booking"] = {
        "calls": calls,
        "answer": {
            "steps": [
                {"metric": "total_cost", "value": optimum},
                {"metric": "bookings_count", "value": len(meetings)},
            ],
            "answer": {"total_cost": optimum, "bookings": assignment},
        },
    }


build_files()
build_records()
build_booking()

(OUT / "fixtures.json").write_text(json.dumps(fixtures, indent=1, ensure_ascii=False), encoding="utf-8")
(OUT / "reference_answers.json").write_text(json.dumps(references, indent=1, ensure_ascii=False), encoding="utf-8")

import verify

for task_id, ref in references.items():
    spec = fixtures[task_id]
    env = AgentEnv(spec["env"])
    for tool, args in ref["calls"]:
        result = env.execute(tool, args)
        assert "error" not in result, (task_id, tool, args, result)
    candidate = {
        "state": env.snapshot(),
        "calls": env.calls,
        "invalid_calls": env.invalid_calls,
        "tool_calls": len(env.calls),
        "rounds": len(ref["calls"]),
        "final_answer_present": True,
        "steps": ref["answer"]["steps"],
        "answer": ref["answer"]["answer"],
    }
    checks, (pok, ptot) = verify.verify(task_id, candidate)
    failures = [name for name, ok in checks if not ok]
    assert not failures, (task_id, failures)
    assert pok == ptot, (task_id, pok, ptot)
    print(f"{task_id}: Referenz-Replay {len(checks)}/{len(checks)} Checks, Prozess {pok}/{ptot}, {len(ref['calls'])} Tool-Calls")
print("fixtures + references geschrieben")
