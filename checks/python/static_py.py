import ast
import json
import sys
from pathlib import Path

SECURITY_CALLS = {"eval", "exec", "compile", "__import__"}
SECURITY_ATTR = {"system", "popen"}
SECURITY_MODULES = {"pickle", "marshal", "shelve"}
AST_MATCH = getattr(ast, "Match", ())


def sloc_of(code):
    count = 0
    for line in code.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            count += 1
    return count


def cyclomatic(node):
    score = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp)):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += len(child.values) - 1
        elif isinstance(child, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            score += sum(len(gen.ifs) + 1 for gen in child.generators)
    return score


class Analyzer(ast.NodeVisitor):
    def __init__(self):
        self.messages = []
        self.security_high = 0
        self.security_medium = 0
        self.functions = []
        self.scopes = [{}]

    def add(self, rule, severity, line, message):
        self.messages.append({"tool": "python", "rule": rule, "severity": severity, "line": line, "message": message})
        if rule.startswith("security/"):
            if severity == "error":
                self.security_high += 1
            else:
                self.security_medium += 1

    def visit_FunctionDef(self, node):
        self.functions.append((node.name, node.lineno, cyclomatic(node)))
        for default in node.args.defaults + [d for d in node.args.kw_defaults if d is not None]:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self.add("mutable-default", "warning", default.lineno, f"Mutable default argument in {node.name}()")
        self.scopes.append({})
        self.generic_visit(node)
        used = self.scopes.pop()
        declared = {name for n in ast.walk(node) if isinstance(n, (ast.Global, ast.Nonlocal)) for name in n.names}
        for name, line in list(used.items()):
            if name.startswith("_") or name in declared:
                continue
            if not self._read_later(node, name):
                self.add("unused-local", "warning", line, f"Unused local variable '{name}' in {node.name}()")

    visit_AsyncFunctionDef = visit_FunctionDef

    def _read_later(self, node, name):
        for child in ast.walk(node):
            if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load) and child.id == name:
                return True
            if isinstance(child, ast.Attribute) and isinstance(child.value, ast.Name) and child.value.id == name:
                return True
            if isinstance(child, ast.AugAssign) and isinstance(child.target, ast.Name) and child.target.id == name:
                return True
        return False

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store) and self.scopes:
            self.scopes[-1].setdefault(node.id, node.lineno)
        self.generic_visit(node)

    def visit_Import(self, node):
        for alias in node.names:
            name = (alias.asname or alias.name).split(".")[0]
            if not self._used_in_tree(name):
                self.add("unused-import", "warning", node.lineno, f"Unused import '{alias.name}'")
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.module == "__future__":
            return
        for alias in node.names:
            name = alias.asname or alias.name
            if name != "*" and not self._used_in_tree(name):
                self.add("unused-import", "warning", node.lineno, f"Unused import '{name}'")
        self.generic_visit(node)

    def _used_in_tree(self, name):
        return any(
            isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load)
            for n in ast.walk(self.root)
        )

    def visit_Compare(self, node):
        for op, comparator in zip(node.ops, node.comparators):
            if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(comparator, ast.Constant) and comparator.value is None:
                self.add("none-compare", "warning", node.lineno, "Use 'is None' / 'is not None' instead of == / !=")
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        if node.type is None:
            self.add("bare-except", "warning", node.lineno, "Bare except hides errors")
        elif isinstance(node.type, ast.Name) and node.type.id == "Exception":
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                self.add("swallowed-exception", "warning", node.lineno, "except Exception: pass swallows errors")
        self.generic_visit(node)

    def visit_Lambda(self, node):
        if getattr(node, "_in_loop", False):
            args = node.args
            params = {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs}
            params |= {a.arg for a in (args.vararg, args.kwarg) if a is not None}
            free = {n.id for n in ast.walk(node.body) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)} - params
            if free & getattr(node, "_loop_vars", set()):
                self.add("late-binding", "warning", node.lineno, "Lambda in loop captures loop variable (late binding)")
        self.generic_visit(node)

    def visit_For(self, node):
        targets = {n.id for n in ast.walk(node.target) if isinstance(n, ast.Name)}
        for child in ast.walk(node):
            if isinstance(child, ast.Lambda):
                child._in_loop = True
                child._loop_vars = getattr(child, "_loop_vars", set()) | targets
        self.generic_visit(node)

    def visit_Call(self, node):
        func = node.func
        if isinstance(func, ast.Name) and func.id in SECURITY_CALLS:
            self.add("security/dynamic-exec", "error", node.lineno, f"Dynamic code execution via {func.id}()")
        if isinstance(func, ast.Attribute):
            if func.attr in SECURITY_ATTR and isinstance(func.value, ast.Name) and func.value.id in {"os", "subprocess", "commands"}:
                self.add("security/shell-exec", "error", node.lineno, f"Shell execution via {func.value.id}.{func.attr}()")
            if func.attr in {"loads", "load"} and isinstance(func.value, ast.Name) and func.value.id in SECURITY_MODULES:
                self.add("security/unsafe-deserialize", "error", node.lineno, f"Unsafe deserialization via {func.value.id}.{func.attr}()")
            if func.attr == "run" and isinstance(func.value, ast.Name) and func.value.id == "subprocess":
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        self.add("security/shell-exec", "error", node.lineno, "subprocess.run(shell=True)")
        self.generic_visit(node)


def duplication_of(code):
    seen = {}
    dup = 0
    total = 0
    for line in code.splitlines():
        norm = "".join(line.split())
        if len(norm) < 24 or norm.startswith("#"):
            continue
        total += 1
        if norm in seen:
            dup += 1
        else:
            seen[norm] = True
    return {"percent": round(100 * dup / total, 1) if total else 0.0, "duplicate_lines": dup}


def main():
    path = Path(sys.argv[1])
    code = path.read_text(encoding="utf-8", errors="replace")
    sloc = sloc_of(code)
    messages = []
    tool_errors = []
    tree = None
    try:
        tree = ast.parse(code)
    except SyntaxError as err:
        messages.append({"tool": "python", "rule": "syntax", "severity": "error", "line": err.lineno or 1, "message": f"SyntaxError: {err.msg}"})
    if tree is not None:
        analyzer = Analyzer()
        analyzer.root = tree
        analyzer.visit(tree)
        complex_funcs = [f for f in analyzer.functions if f[2] > 10]
        for name, line, score in complex_funcs:
            analyzer.messages.append({"tool": "python", "rule": "complexity", "severity": "warning", "line": line, "message": f"Function '{name}' has cyclomatic complexity {score}"})
        messages = analyzer.messages
        complexity = {"warnings": len(complex_funcs), "max": max([f[2] for f in analyzer.functions], default=0), "functions": len(analyzer.functions)}
        security_high = analyzer.security_high
        security_medium = analyzer.security_medium
        solid_messages = []

        def solid_add(rule, line, message):
            solid_messages.append({"tool": "python", "rule": rule, "severity": "warning", "line": line, "message": message})

        class_defs = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        dataclass_names = {c.name for c in class_defs if any(isinstance(d, ast.Name) and d.id == "dataclass" or isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.func.id == "dataclass" for d in c.decorator_list)}
        class_names = {c.name for c in class_defs} - dataclass_names

        def is_interface(c):
            if any((isinstance(b, ast.Name) and b.id in ("ABC", "Protocol")) or (isinstance(b, ast.Attribute) and b.attr in ("ABC", "Protocol")) for b in c.bases):
                return True
            methods = [n for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            return bool(methods) and all(
                any(isinstance(d, ast.Name) and d.id == "abstractmethod" for d in m.decorator_list)
                or all(isinstance(st, ast.Pass) or (isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and st.value.value is Ellipsis) for st in m.body)
                for m in methods
            )

        def method_count(c):
            return len([n for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))])

        interfaces = [c for c in class_defs if is_interface(c)]
        concretes = [c for c in class_defs if c not in interfaces]
        god = [c for c in concretes if method_count(c) > 8]
        fat = [c for c in interfaces if method_count(c) > 5]
        switch_lines = []
        string_continuations = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name) and any(isinstance(c, ast.Constant) and isinstance(c.value, str) for c in n.test.comparators):
                if len(n.orelse) == 1 and isinstance(n.orelse[0], ast.If):
                    string_continuations.add(id(n.orelse[0]))
        for n in ast.walk(tree):
            if isinstance(n, AST_MATCH) and len(n.cases) > 4:
                switch_lines.append(n.lineno)
            if isinstance(n, ast.If) and id(n) not in string_continuations:
                chain = 0
                cur = n
                while isinstance(cur, ast.If) and isinstance(cur.test, ast.Compare) and isinstance(cur.test.left, ast.Name) and any(isinstance(c, ast.Constant) and isinstance(c.value, str) for c in cur.test.comparators):
                    chain += 1
                    cur = cur.orelse[0] if len(cur.orelse) == 1 and isinstance(cur.orelse[0], ast.If) else None
                if chain > 4:
                    switch_lines.append(n.lineno)
        fn_all = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        global_statements = [n for n in ast.walk(tree) if isinstance(n, ast.Global)]
        globals_use = len(global_statements)
        globals_use += len([n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("globals", "locals")])
        module_mutables = set()
        for n in tree.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, (ast.Dict, ast.List, ast.Set)):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        module_mutables.add(t.id)
        if module_mutables:
            for f in fn_all:
                loaded = {n.id for n in ast.walk(f) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
                globals_use += len(loaded & module_mutables)
        concrete_news = [
            n for c in concretes for n in ast.walk(c)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in class_names and not n.func.id.endswith(("Error", "Exception"))
        ]
        new_in_class = len(concrete_news)
        typed = 0
        for f in fn_all:
            args = [a for a in f.args.posonlyargs + f.args.args + f.args.kwonlyargs if a.arg not in ("self", "cls")]
            if all(a.annotation is not None for a in args) and f.returns is not None:
                typed += 1
        coverage = typed / len(fn_all) if fn_all else 0.0
        solid_score = 100
        if len(concretes) <= 1:
            solid_score -= 25
            solid_add("solid/srp-single-class", 1, "Everything in one class/function (single responsibility)")
        for c in god:
            solid_add("solid/srp-god-class", c.lineno, f"Class '{c.name}' has {method_count(c)} methods (single responsibility)")
        solid_score -= min(50, 25 * len(god))
        if not interfaces and len(concretes) > 1:
            solid_score -= 20
            solid_add("solid/dip-no-abstraction", 1, "No interfaces/abstractions between components")
        for c in fat:
            solid_add("solid/isp-fat-interface", c.lineno, f"Interface '{c.name}' has {method_count(c)} methods (interface segregation)")
        solid_score -= min(30, 15 * len(fat))
        for line in switch_lines:
            solid_add("solid/ocp-type-switch", line, "Long type-switch chain instead of polymorphism")
        solid_score -= min(30, 15 * len(switch_lines))
        for n in global_statements:
            solid_add("solid/dip-globals", n.lineno, "Global state instead of injected dependencies")
        solid_score -= min(40, 20 * globals_use)
        for n in concrete_news:
            solid_add("solid/dip-concrete-new", n.lineno, f"Concrete instantiation of '{n.func.id}' inside class instead of injection")
        solid_score -= min(30, 10 * new_in_class)
        if coverage < 0.8:
            solid_score -= 15
            solid_add("modern/untyped", 1, f"Only {round(coverage * 100)}% of functions fully typed")
        solid_score = int(max(0, min(100, solid_score)))
        solid_details = {
            "classes": len(concretes),
            "interfaces": len(interfaces),
            "max_class_methods": max([method_count(c) for c in concretes], default=0),
            "god_classes": len(god),
            "fat_interfaces": len(fat),
            "type_switches": len(switch_lines),
            "globals": globals_use,
            "new_in_class": new_in_class,
            "typed_coverage": round(coverage, 2),
            "score": solid_score,
        }
    else:
        complexity = {"warnings": 0, "max": 0, "functions": 0}
        security_high = 0
        security_medium = 0
        solid_messages = []
        solid_score = 0
        solid_details = {}
    errors = sum(1 for m in messages if m["severity"] == "error")
    warnings = sum(1 for m in messages if m["severity"] == "warning")
    basis = max(sloc, 60)
    weighted = errors * 4 + warnings * 0.5 + security_high * 8 + security_medium * 4
    density = (weighted / basis) * 1000 if sloc else 0
    static_score = round(100 * max(0, 1 - density / 120)) if sloc and tree is not None else 0
    report = {
        "ok": True,
        "schema": 1,
        "sloc": sloc,
        "totals": {"errors": errors, "warnings": warnings},
        "density": {
            "weighted": round(weighted, 1),
            "weighted_per_kloc": round(density, 1),
            "errors_per_kloc": round(errors / sloc * 1000, 1) if sloc else None,
            "warnings_per_kloc": round(warnings / sloc * 1000, 1) if sloc else None,
            "basis_lines": basis,
        },
        "security": {"high": security_high, "medium": security_medium, "findings": [m for m in messages if m["rule"].startswith("security/")][:10]},
        "complexity": complexity,
        "solid": solid_details,
        "duplication": duplication_of(code),
        "format": {},
        "scores": {"static": static_score, "security": round(max(0, 100 - security_high * 15 - security_medium * 5)), "solid": solid_score},
        "messages": (messages + solid_messages)[:40],
        "tool_errors": tool_errors,
    }
    print(json.dumps(report))


if __name__ == "__main__":
    main()