import json

REQUIRED_ARGS = {
    "list_files": [],
    "read_file": ["path"],
    "write_file": ["path", "content"],
    "move_file": ["src", "dst"],
    "delete_file": ["path"],
    "query_records": ["collection"],
    "get_record": ["collection", "id"],
    "update_record": ["collection", "id", "fields"],
    "insert_record": ["collection", "record"],
    "delete_record": ["collection", "id"],
    "search_rooms": [],
    "list_bookings": [],
    "book_room": ["room_id", "date", "slot", "meeting_id"],
    "cancel_booking": ["booking_id"],
    "get_budget": [],
}

STRING_ARGS = {"path", "src", "dst", "collection", "id", "room_id", "date", "slot", "meeting_id", "booking_id", "content"}
DICT_ARGS = {"fields", "record", "filter"}


class AgentEnv:
    def __init__(self, spec):
        self.spec = spec
        self.reset()

    def reset(self):
        self.files = dict(self.spec.get("files") or {})
        self.store = {}
        for collection, records in (self.spec.get("store") or {}).items():
            self.store[collection] = {rec["id"]: dict(rec) for rec in records}
        self.bookings = {}
        self.next_booking = 1
        self.calls = []
        self.invalid_calls = 0

    def spent(self):
        return sum(b["cost"] for b in self.bookings.values())

    def snapshot(self):
        return {
            "files": dict(self.files),
            "store": {col: {rid: dict(rec) for rid, rec in records.items()} for col, records in self.store.items()},
            "bookings": [dict(b) for b in self.bookings.values()],
            "spent": self.spent(),
        }

    def execute(self, tool, args_json):
        if tool not in REQUIRED_ARGS:
            self.invalid_calls += 1
            self.calls.append({"tool": tool, "args": None, "ok": False, "invalid": True})
            return {"error": f"unknown tool: {tool}"}
        if isinstance(args_json, str):
            try:
                args = json.loads(args_json) if args_json.strip() else {}
            except ValueError:
                self.invalid_calls += 1
                self.calls.append({"tool": tool, "args": None, "ok": False, "invalid": True})
                return {"error": "arguments are not valid JSON"}
        else:
            args = args_json
        if not isinstance(args, dict):
            self.invalid_calls += 1
            self.calls.append({"tool": tool, "args": None, "ok": False, "invalid": True})
            return {"error": "arguments must be a JSON object"}
        for name in REQUIRED_ARGS[tool]:
            if name not in args:
                self.invalid_calls += 1
                self.calls.append({"tool": tool, "args": args, "ok": False, "invalid": True})
                return {"error": f"missing required argument: {name}"}
        for name, value in args.items():
            if name in STRING_ARGS and not isinstance(value, str):
                self.invalid_calls += 1
                self.calls.append({"tool": tool, "args": args, "ok": False, "invalid": True})
                return {"error": f"argument {name} must be a string"}
            if name in DICT_ARGS and not isinstance(value, dict):
                self.invalid_calls += 1
                self.calls.append({"tool": tool, "args": args, "ok": False, "invalid": True})
                return {"error": f"argument {name} must be an object"}
            if name == "min_capacity" and not isinstance(value, int):
                self.invalid_calls += 1
                self.calls.append({"tool": tool, "args": args, "ok": False, "invalid": True})
                return {"error": "argument min_capacity must be an integer"}
        handler = getattr(self, "tool_" + tool)
        result = handler(args)
        ok = "error" not in result
        self.calls.append({"tool": tool, "args": args, "ok": ok, "invalid": False})
        return result

    def tool_list_files(self, args):
        prefix = args.get("path", "")
        return {"files": sorted(p for p in self.files if p.startswith(prefix))}

    def tool_read_file(self, args):
        path = args["path"]
        if path not in self.files:
            return {"error": f"file not found: {path}"}
        return {"path": path, "content": self.files[path]}

    def tool_write_file(self, args):
        self.files[args["path"]] = args["content"]
        return {"ok": True, "path": args["path"]}

    def tool_move_file(self, args):
        src, dst = args["src"], args["dst"]
        if src not in self.files:
            return {"error": f"file not found: {src}"}
        if dst in self.files:
            return {"error": f"destination already exists: {dst}"}
        self.files[dst] = self.files.pop(src)
        return {"ok": True, "src": src, "dst": dst}

    def tool_delete_file(self, args):
        path = args["path"]
        if path not in self.files:
            return {"error": f"file not found: {path}"}
        del self.files[path]
        return {"ok": True, "path": path}

    def collection(self, name):
        return self.store.get(name)

    def tool_query_records(self, args):
        records = self.collection(args["collection"])
        if records is None:
            return {"error": f"unknown collection: {args['collection']}"}
        flt = args.get("filter") or {}
        matched = [dict(rec) for rec in records.values() if all(rec.get(k) == v for k, v in flt.items())]
        matched.sort(key=lambda r: r["id"])
        return {"records": matched}

    def tool_get_record(self, args):
        records = self.collection(args["collection"])
        if records is None:
            return {"error": f"unknown collection: {args['collection']}"}
        rec = records.get(args["id"])
        if rec is None:
            return {"error": f"record not found: {args['id']}"}
        return {"record": dict(rec)}

    def tool_update_record(self, args):
        records = self.collection(args["collection"])
        if records is None:
            return {"error": f"unknown collection: {args['collection']}"}
        rec = records.get(args["id"])
        if rec is None:
            return {"error": f"record not found: {args['id']}"}
        if "id" in args["fields"]:
            return {"error": "changing the record id is not allowed"}
        rec.update(args["fields"])
        return {"ok": True, "record": dict(rec)}

    def tool_insert_record(self, args):
        record = args["record"]
        rid = record.get("id")
        if not isinstance(rid, str) or not rid:
            return {"error": "record must have a non-empty string id"}
        col_name = args["collection"]
        records = self.store.setdefault(col_name, {})
        if rid in records:
            return {"error": f"record already exists: {rid}"}
        records[rid] = dict(record)
        return {"ok": True, "id": rid}

    def tool_delete_record(self, args):
        records = self.collection(args["collection"])
        if records is None:
            return {"error": f"unknown collection: {args['collection']}"}
        if args["id"] not in records:
            return {"error": f"record not found: {args['id']}"}
        del records[args["id"]]
        return {"ok": True, "id": args["id"]}

    def tool_search_rooms(self, args):
        min_capacity = args.get("min_capacity", 0)
        rooms = [dict(r) for r in self.spec.get("rooms", []) if r["capacity"] >= min_capacity]
        return {"rooms": rooms, "date": self.spec.get("date"), "slots": self.spec.get("slots", [])}

    def tool_list_bookings(self, args):
        return {"bookings": [dict(b) for b in self.bookings.values()]}

    def tool_book_room(self, args):
        room = next((r for r in self.spec.get("rooms", []) if r["id"] == args["room_id"]), None)
        if room is None:
            return {"error": f"unknown room: {args['room_id']}"}
        if args["date"] != self.spec.get("date"):
            return {"error": f"bookings are only possible on {self.spec.get('date')}"}
        if args["slot"] not in self.spec.get("slots", []):
            return {"error": f"unknown slot: {args['slot']}"}
        meeting = next((m for m in self.spec.get("meetings", []) if m["id"] == args["meeting_id"]), None)
        if meeting is None:
            return {"error": f"unknown meeting: {args['meeting_id']}"}
        if any(b["meeting_id"] == meeting["id"] for b in self.bookings.values()):
            return {"error": f"meeting already booked: {meeting['id']}"}
        if room["capacity"] < meeting["attendees"]:
            return {"error": f"room {room['id']} capacity {room['capacity']} < {meeting['attendees']} attendees"}
        if any(b["room_id"] == room["id"] and b["slot"] == args["slot"] for b in self.bookings.values()):
            return {"error": f"room {room['id']} already booked at {args['slot']}"}
        if self.spent() + room["cost"] > self.spec.get("budget", 0):
            return {"error": "budget exceeded"}
        booking_id = f"B{self.next_booking}"
        self.next_booking += 1
        booking = {"booking_id": booking_id, "room_id": room["id"], "date": args["date"], "slot": args["slot"], "meeting_id": meeting["id"], "cost": room["cost"]}
        self.bookings[booking_id] = booking
        return {"ok": True, "booking": dict(booking)}

    def tool_cancel_booking(self, args):
        booking = self.bookings.get(args["booking_id"])
        if booking is None:
            return {"error": f"booking not found: {args['booking_id']}"}
        del self.bookings[args["booking_id"]]
        return {"ok": True, "cancelled": dict(booking)}

    def tool_get_budget(self, args):
        return {"budget": self.spec.get("budget", 0), "spent": self.spent()}
