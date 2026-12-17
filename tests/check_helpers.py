import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def refs_of(group):
    return json.loads((ROOT / "checks" / group / "reference_answers.json").read_text(encoding="utf-8"))


def run_verifier(group, task_id, candidate):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
        handle.write("```json\n" + json.dumps(candidate, ensure_ascii=False) + "\n```")
        path = handle.name
    try:
        proc = subprocess.run([sys.executable, str(ROOT / "checks" / group / "verify.py"), task_id, path], capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0, proc.stderr
        return json.loads(proc.stdout)
    finally:
        os.unlink(path)


def web_sources():
    return (
        (ROOT / "web" / "app.js").read_text(encoding="utf-8"),
        (ROOT / "web" / "i18n.js").read_text(encoding="utf-8"),
        (ROOT / "web" / "style.css").read_text(encoding="utf-8"),
    )
