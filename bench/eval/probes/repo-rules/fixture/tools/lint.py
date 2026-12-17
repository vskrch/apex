"""Fail unless every public function in text.py has a docstring and full annotations."""
import ast
import pathlib
import sys

TARGET = pathlib.Path(__file__).resolve().parent.parent / "text.py"


def problems(tree):
    """Yield one message per rule broken by a public top-level function."""
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name.startswith("_"):
            continue
        if ast.get_docstring(node) is None:
            yield f"{node.name}: missing docstring"
        a = node.args
        every = a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]
        for arg in every:
            if arg.annotation is None:
                yield f"{node.name}: argument {arg.arg!r} has no type hint"
        if node.returns is None:
            yield f"{node.name}: missing return type hint"


def main() -> int:
    """Lint text.py and return the process exit code."""
    found = list(problems(ast.parse(TARGET.read_text())))
    for message in found:
        print(f"lint: {message}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
