import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from verify_common import write_fixture_files

SNIPPETS = {
    "s_closure": ("python", "funcs = []\nfor i in range(3):\n    funcs.append(lambda: i)\nprint([f() for f in funcs])\n"),
    "s_generator": ("python", "def gen():\n    x = yield 1\n    yield x + 10\ng = gen()\nprint(next(g))\nprint(g.send(5))\n"),
    "s_mutation": ("python", "a = [1, 2, 3, 4]\nfor x in a:\n    if x % 2 == 0:\n        a.remove(x)\nprint(a)\n"),
    "s_exception": ("python", "def f():\n    try:\n        return 1\n    finally:\n        return 2\nprint(f())\n"),
    "s_js_coercion": ("javascript", "console.log([] + []);\nconsole.log([] + {});\nconsole.log(1 + \"2\" - 1);\nconsole.log(typeof NaN);\n"),
    "s_js_async": ("javascript", "console.log(\"A\");\nsetTimeout(() => console.log(\"B\"), 0);\nPromise.resolve().then(() => console.log(\"C\"));\nconsole.log(\"D\");\n"),
}


def run_snippet(lang, code):
    command = [sys.executable, "-c", code] if lang == "python" else ["node", "-e", code]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"snippet failed: {proc.stderr}")
    return proc.stdout


fixtures = {}
references = {}
for task_id, (lang, code) in SNIPPETS.items():
    stdout = run_snippet(lang, code)
    line_count = len(stdout.splitlines())
    fixtures[task_id] = {"lang": lang, "snippet": code, "stdout": stdout, "line_count": line_count}
    references[task_id] = {
        "steps": [{"metric": "line_count", "value": line_count}],
        "answer": {"stdout": stdout},
    }

if __name__ == "__main__":
    write_fixture_files(OUT, fixtures, references)
    print("semantics fixtures + references geschrieben")
    for task_id, f in fixtures.items():
        print(task_id, f["lang"], "lines:", f["line_count"], "stdout:", repr(f["stdout"]))
