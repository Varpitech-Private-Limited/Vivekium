"""The process that parses a coding answer (`syntax.check` starts it), and says
where its comments are.

It loads the standard library and one grammar, so that it starts quickly.
"""
# shortcut: kept only to drain reviews owed by completed papers; remove once none is owed (REVIEW_MAX_WAIT 48h after release)
from __future__ import annotations

import ast
import importlib
import io
import json
import sys
import tokenize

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

#: Directives that only hold words for a person, beside the comments.
_NOTES = frozenset({"preproc_region", "preproc_endregion", "preproc_error", "preproc_warning"})
_PLAIN_STRINGS = frozenset({"string", "string_literal", "concatenated_string", "raw_string_literal"})


def _read_python(source: bytes) -> tuple[Fault, Asides, bool]:
    text = source.decode("utf-8")
    lines = text.split("\n")
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line.encode("utf-8")) + 1)

    def at(row: int, column: int) -> int:
        return starts[row - 1] + len(lines[row - 1][:column].encode("utf-8"))

    asides: Asides = []
    located = True
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                asides.append((at(*token.start), at(*token.end)))
    except (tokenize.TokenError, SyntaxError):
        located = False
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return (max(exc.lineno or 1, 1), ""), asides, located
    for node in ast.walk(tree):
        # A string that is a whole statement, as a docstring is, does nothing.
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            said = node.value
            asides.append((starts[said.lineno - 1] + said.col_offset, starts[said.end_lineno - 1] + said.end_col_offset))
    return None, asides, located


def _read_grammar(language: str, source: bytes) -> tuple[Fault, Asides, bool]:
    """Walked without recursion: the candidate chooses how deep the tree is.
    Text the grammar could not read may hold a comment it did not see."""
    import tree_sitter  # noqa: PLC0415

    _, module, grammar = PARSERS[language]
    parser = tree_sitter.Parser(tree_sitter.Language(getattr(importlib.import_module(module), grammar)()))
    cursor = parser.parse(source).walk()
    fault: Fault = None
    asides: Asides = []
    located = True
    while True:
        node = cursor.node
        located = located and not node.is_error
        if fault is None and (node.is_missing or node.is_error):
            fault = node.start_point[0] + 1, node.type if node.is_missing and not node.is_named else ""
        aside = "comment" in node.type or node.type in _NOTES or (
            node.type == "expression_statement"
            and node.named_child_count == 1 and node.named_child(0).type in _PLAIN_STRINGS
        )
        if aside:
            said = node.named_child(0) if node.type == "expression_statement" else node
            asides.append((said.start_byte, said.end_byte))
        elif cursor.goto_first_child():
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return fault, asides, located


def main() -> None:
    """The code on standard input, one line of JSON out: null when the parser
    gave up, or [the first fault or null, the asides, whether all were found]."""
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
