"""The process that parses a coding answer (`syntax.check` starts it), and says
where its comments are.

It loads the standard library and one grammar, so that it starts quickly.
"""
from __future__ import annotations

import ast
import importlib
import json
import re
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

#: (line, the mark that is missing or "") of the first fault, or None.
Fault = tuple[int, str] | None
#: Where text stands that the program does not use, as (first byte, last byte).
Asides = list[tuple[int, int]]

#: A string is matched only so that a "#" inside it is not read as a comment.
_PYTHON_TEXT = re.compile(
    rb"\"\"\"(?:\\.|[^\\])*?(?:\"\"\"|\Z)|'''(?:\\.|[^\\])*?(?:'''|\Z)"
    rb"|\"(?:\\.|[^\"\\\n])*+\"?|'(?:\\.|[^'\\\n])*+'?|(?P<comment>#[^\n]*)",
    re.DOTALL,
)
#: Directives that hold words for a person or a tool, beside the comments.
_NOTES = frozenset({
    "preproc_region", "preproc_endregion", "preproc_error", "preproc_warning", "preproc_pragma", "preproc_call",
})
_PLAIN_STRINGS = frozenset({"string", "string_literal", "concatenated_string", "raw_string_literal"})


def _read_python(source: bytes) -> tuple[Fault, Asides]:
    asides = [match.span() for match in _PYTHON_TEXT.finditer(source) if match["comment"]]
    try:
        tree = ast.parse(source.decode("utf-8"))
    except SyntaxError as exc:
        return (max(exc.lineno or 1, 1), ""), asides
    starts = [0, *(at + 1 for at, byte in enumerate(source) if byte == 10)]
    for node in ast.walk(tree):
        # A string that is a whole statement, as a docstring is, does nothing.
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            asides.append((starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset))
    return None, asides


def _read_grammar(language: str, source: bytes) -> tuple[Fault, Asides]:
    """Walked without recursion: the candidate chooses how deep the tree is."""
    import tree_sitter  # noqa: PLC0415

    _, module, grammar = PARSERS[language]
    parser = tree_sitter.Parser(tree_sitter.Language(getattr(importlib.import_module(module), grammar)()))
    cursor = parser.parse(source).walk()
    fault: Fault = None
    asides: Asides = []
    while True:
        node = cursor.node
        if fault is None and (node.is_missing or node.is_error):
            fault = node.start_point[0] + 1, node.type if node.is_missing and not node.is_named else ""
        aside = "comment" in node.type or node.type in _NOTES or (
            node.type == "expression_statement"
            and node.named_child_count == 1 and node.named_child(0).type in _PLAIN_STRINGS
        )
        if aside:
            asides.append((node.start_byte, node.end_byte))
        elif cursor.goto_first_child():
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return fault, asides


def main() -> None:
    """The code on standard input, one line of JSON out: null when the parser
    gave up, or [the first fault or null, the asides]."""
    if sys.platform != "win32":  # the worker is Linux; a developer's machine has no such limit
        import resource  # noqa: PLC0415

        resource.setrlimit(resource.RLIMIT_AS, (_MEMORY_BYTES, _MEMORY_BYTES))
    language, source = sys.argv[1], sys.stdin.buffer.read()
    try:
        found = _read_python(source) if language == "python" else _read_grammar(language, source)
    except (RecursionError, MemoryError):  # too deep to read, which is no fault of syntax
        print("null")
        return
    print(json.dumps(found))


if __name__ == "__main__":
    main()
