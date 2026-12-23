"""The process that parses a coding answer (`syntax.check` starts it).

It loads the standard library and one grammar, so that it starts quickly.
"""
from __future__ import annotations

import ast
import importlib
import json
import sys

#: key: (its name for a person, the module of its grammar, the grammar in it).
#: Python is parsed by Python itself.
PARSERS: dict[str, tuple[str, str, str]] = {
    "python": ("Python", "", ""),
    "javascript": ("JavaScript", "tree_sitter_javascript", "language"),
    "typescript": ("TypeScript", "tree_sitter_typescript", "language_typescript"),
    "java": ("Java", "tree_sitter_java", "language"),
    "csharp": ("C#", "tree_sitter_c_sharp", "language"),
    "cpp": ("C++", "tree_sitter_cpp", "language"),
    "go": ("Go", "tree_sitter_go", "language"),
}
_MEMORY_BYTES = 512 * 1024 * 1024



def _python_fault(source: bytes) -> tuple[int, str] | None:
    try:
        ast.parse(source.decode("utf-8"))
    except SyntaxError as exc:
        return max(exc.lineno or 1, 1), ""
    return None


def _grammar_fault(language: str, source: bytes) -> tuple[int, str] | None:
    """The first fault as (line, the mark that is missing or ""). Walked without
    recursion: the candidate chooses how deep the tree is."""
    import tree_sitter  # noqa: PLC0415

    _, module, grammar = PARSERS[language]
    parser = tree_sitter.Parser(tree_sitter.Language(getattr(importlib.import_module(module), grammar)()))
    cursor = parser.parse(source).walk()
    while True:
        node = cursor.node
        if node.is_missing or node.is_error:
            mark = node.type if node.is_missing and not node.is_named else ""
            return node.start_point[0] + 1, mark
        if node.has_error and cursor.goto_first_child():
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return None


def main() -> None:
    """The code on standard input, one line of JSON out: [] when it parses,
    [line, mark] at its first fault, null when the parser gave up."""
    if sys.platform != "win32":  # the worker is Linux; a developer's machine has no such limit
        import resource  # noqa: PLC0415

        resource.setrlimit(resource.RLIMIT_AS, (_MEMORY_BYTES, _MEMORY_BYTES))
    language, source = sys.argv[1], sys.stdin.buffer.read()
    try:
        fault = _python_fault(source) if language == "python" else _grammar_fault(language, source)
    except (RecursionError, MemoryError):  # too deep to read, which is no fault of syntax
        print("null")
        return
    print(json.dumps(list(fault or ())))


if __name__ == "__main__":
    main()
