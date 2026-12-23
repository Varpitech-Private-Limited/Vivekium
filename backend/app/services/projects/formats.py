"""The format registry: one table row per file format.

ADDING A FORMAT IS ONE ENTRY in `FORMATS`: its extension, its family, the label
people read, and the name of the reader in `parsers.READERS` that opens it. A
format with no reader carries the reason instead, and is RECORDED as not read,
never guessed at from its name. `tests/test_project_formats.py` holds every row
to that: a reader that does not exist, or a readable format with no fixture,
fails the build.

Families group formats by how they are read, not by discipline: a Verilog file
and a Python file are both `source_code` to the reader even though one is
electronics evidence and the other software evidence. The discipline comes from
`DOMAIN_BY_LABEL`.
"""
from __future__ import annotations

import posixpath
from dataclasses import dataclass

FAMILY_SOURCE = "source_code"
FAMILY_DOCUMENT = "document"
FAMILY_PRESENTATION = "presentation"
FAMILY_DATA = "structured_data"
FAMILY_SPREADSHEET = "spreadsheet"
FAMILY_NOTEBOOK = "notebook"
FAMILY_ARCHIVE = "archive"
FAMILY_CAD = "cad"
FAMILY_IMAGE = "image"
FAMILY_MANIFEST = "manifest"
FAMILY_CONFIG = "config"
FAMILY_UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class Classification:
    family: str
    #: Language for source files, format label otherwise ("PDF", "STEP", ...).
    label: str
    #: The key in `parsers.READERS`, or None when nothing here opens the format.
    reader: str | None = None
    #: Why the file is not read. Always present when `reader` is None.
    limitation: str | None = None

    @property
    def supported(self) -> bool:
        return self.reader is not None


def _rows(
    family: str, reader: str | None, labels: dict[str, str], limitation: str | None = None
) -> dict[str, Classification]:
    return {
        extension: Classification(family, label, reader, limitation)
        for label, extensions in labels.items()
        for extension in extensions.split()
    }


_NOT_READ_MEDIA = "Pictures, sound and video are listed but not looked at or listened to."
_NOT_READ_ARCHIVE = "Only ZIP archives are opened. Pack these files into the ZIP instead."
_NOT_READ_CAD = (
    "This design format is closed, so its contents were not read. Export it as "
    "STEP, DXF, IFC or PDF to have it read."
)
_NOT_READ_OFFICE = (
    "This older office format is not read. Save it as DOCX, XLSX, PPTX or PDF "
    "to have it read."
)
_NOT_READ_BINARY = "This is a compiled or binary file, so it was not opened."
_NOT_READ_UNKNOWN = "No safe reader exists for this format, so it was not read."

FORMATS: dict[str, Classification] = {
    # ── Programs, in any field ───────────────────────────────────────────────
    **_rows(FAMILY_SOURCE, "source", {
        "Python": ".py .pyw", "JavaScript": ".js .jsx .mjs .cjs", "TypeScript": ".ts .tsx",
        "Vue": ".vue", "Svelte": ".svelte", "Java": ".java", "C": ".c .h",
        "C++": ".cpp .cc .cxx .hpp", "C#": ".cs", "Go": ".go", "Rust": ".rs",
        "Kotlin": ".kt .kts", "Swift": ".swift", "PHP": ".php", "Ruby": ".rb",
        "Shell": ".sh .bash", "PowerShell": ".ps1", "SQL": ".sql", "R": ".r",
        "MATLAB": ".m", "Scala": ".scala", "Dart": ".dart", "Lua": ".lua",
        "Julia": ".jl", "Fortran": ".f90 .f95 .for", "Perl": ".pl", "Elixir": ".ex .exs",
        "Haskell": ".hs", "F#": ".fs", "Solidity": ".sol", "COBOL": ".cbl .cob",
        "Visual Basic": ".vb .bas", "GraphQL": ".graphql .gql", "Protocol Buffers": ".proto",
        "CSS": ".css .scss .less",
        # Statistics and research
        "Stata": ".do .ado", "SAS": ".sas", "SPSS syntax": ".sps",
        # Electronics, embedded and control
        "Verilog": ".v", "SystemVerilog": ".sv", "VHDL": ".vhd .vhdl",
        "Arduino C++": ".ino", "Assembly": ".asm .s", "SPICE": ".cir .sp .net",
        "PLC structured text": ".st .scl",
        # Making and simulation
        "G-code": ".gcode .nc", "OpenSCAD": ".scad", "Modelica": ".mo",
    }),
    **_rows(FAMILY_CONFIG, "config", {
        "Terraform": ".tf .tfvars .hcl", "Bicep": ".bicep",
    }),
    # ── Documents and presentations ──────────────────────────────────────────
    **_rows(FAMILY_DOCUMENT, "pdf", {"PDF": ".pdf"}),
    **_rows(FAMILY_DOCUMENT, "docx", {"Word document": ".docx"}),
    **_rows(FAMILY_DOCUMENT, "odf", {"OpenDocument text": ".odt"}),
    **_rows(FAMILY_DOCUMENT, "text", {
        "Markdown": ".md .markdown .mdx", "Text": ".txt", "reStructuredText": ".rst",
        "HTML": ".html .htm", "Rich text": ".rtf", "LaTeX": ".tex",
    }),
    **_rows(FAMILY_PRESENTATION, "pptx", {"PowerPoint": ".pptx"}),
    **_rows(FAMILY_PRESENTATION, "odf", {"OpenDocument presentation": ".odp"}),
    # ── Spreadsheets, notebooks and data ─────────────────────────────────────
    **_rows(FAMILY_SPREADSHEET, "delimited", {"CSV": ".csv", "TSV": ".tsv"}),
    **_rows(FAMILY_SPREADSHEET, "xlsx", {"Excel workbook": ".xlsx .xlsm"}),
    **_rows(FAMILY_SPREADSHEET, "odf", {"OpenDocument spreadsheet": ".ods"}),
    **_rows(FAMILY_NOTEBOOK, "notebook", {"Jupyter notebook": ".ipynb"}),
    **_rows(FAMILY_DATA, "config", {
        "JSON": ".json .jsonl .geojson", "YAML": ".yaml .yml", "XML": ".xml",
        "TOML": ".toml", "Settings file": ".ini .cfg .conf .properties",
        "Process model": ".bpmn", "Map data": ".kml .gpx",
    }),
    # ── Engineering design: metadata only, and labelled so ───────────────────
    **_rows(FAMILY_CAD, "cad", {
        "STEP": ".step .stp", "IGES": ".iges .igs", "STL": ".stl", "DXF": ".dxf",
        "IFC": ".ifc", "OBJ": ".obj", "KiCad": ".kicad_sch .kicad_pcb",
    }),
    **_rows(FAMILY_ARCHIVE, "archive", {"ZIP": ".zip"}),
    # ── Known and not read, with the reason ──────────────────────────────────
    **_rows(FAMILY_CAD, None, {
        "DWG": ".dwg", "SolidWorks": ".sldprt .sldasm .slddrw", "Fusion 360": ".f3d",
        "CATIA": ".catpart .catproduct", "Inventor": ".ipt .iam", "Revit": ".rvt .rfa",
        "3MF": ".3mf",
    }, _NOT_READ_CAD),
    **_rows(FAMILY_DOCUMENT, None, {
        "Older Word document": ".doc", "Older Excel workbook": ".xls",
        "Older PowerPoint": ".ppt", "Project plan": ".mpp",
    }, _NOT_READ_OFFICE),
    **_rows(FAMILY_ARCHIVE, None, {
        "TAR": ".tar .gz .tgz .bz2 .xz", "7-Zip": ".7z", "RAR": ".rar",
    }, _NOT_READ_ARCHIVE),
    **_rows(FAMILY_IMAGE, None, {
        "Picture": ".png .jpg .jpeg .gif .svg .webp .bmp .tif .tiff .ico .psd .ai",
        "Sound or video": ".mp3 .wav .mp4 .mov .avi .mkv .webm",
    }, _NOT_READ_MEDIA),
    **_rows(FAMILY_UNSUPPORTED, None, {
        "Program": ".exe .dll .so .dylib .bin .o .a .class .jar .war .apk .pyc .wasm",
        "Trained model": ".pkl .pickle .joblib .h5 .pt .pth .onnx .ckpt",
        "Database file": ".db .sqlite .sqlite3 .mdb .parquet",
        "Font": ".ttf .otf .woff .woff2",
    }, _NOT_READ_BINARY),
}

#: Files known by name, whatever their extension: build and dependency files.
MANIFEST_FILENAMES: frozenset[str] = frozenset(
    {
        "package.json", "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg",
        "pipfile", "go.mod", "cargo.toml", "pom.xml", "build.gradle",
        "build.gradle.kts", "gemfile", "composer.json", "mix.exs", "pubspec.yaml",
        "cmakelists.txt", "makefile", "docker-compose.yml", "docker-compose.yaml",
        "compose.yml", "compose.yaml", "environment.yml", "description",
    }
)

#: Extensionless documents. `octocat/Hello-World` is one bare `README`.
DOCUMENT_FILENAMES: frozenset[str] = frozenset(
    {"readme", "changelog", "contributing", "notice", "authors"}
)

#: Lockfiles restate a manifest; a licence and an owners list describe no work.
SKIPPED_FILENAMES: dict[str, str] = {
    **dict.fromkeys(
        (
            "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock",
            "cargo.lock", "gemfile.lock", "composer.lock", "go.sum", "npm-shrinkwrap.json",
        ),
        "This generated list repeats the dependency file, which was read.",
    ),
    **dict.fromkeys(
        ("license", "licence", "license.md", "license.txt", "copying", "codeowners"),
        "Licence and ownership notices describe no work.",
    ),
}

#: Generated, dependency and tool directories: bulk, not evidence.
IGNORED_DIRECTORIES: frozenset[str] = frozenset(
    {
        "node_modules", "dist", "build", "out", "target", "vendor", "obj",
        ".venv", "venv", "env", "__pycache__", ".git", ".hg", ".svn", ".idea",
        ".vscode", ".vs", "coverage", ".next", ".nuxt", ".terraform",
        "bower_components", "site-packages", ".mypy_cache", ".pytest_cache",
        ".ruff_cache", "eggs", ".gradle", ".dart_tool", "pods", "__macosx",
        ".ipynb_checkpoints",
    }
)

#: Files that commonly hold credentials. Never opened, whatever their format.
_SECRET_NAMES = frozenset({".env", "id_rsa", "id_ed25519", "credentials.json", ".npmrc", ".netrc"})
_SECRET_EXTENSIONS = frozenset({".pem", ".key", ".p12", ".pfx", ".jks", ".keystore"})
_SECRET = Classification(
    FAMILY_CONFIG, "Credentials file", None,
    "This file commonly holds passwords or keys, so it was not opened.",
)

#: The field of work a label belongs to. A source language that is absent is
#: software; a document says nothing about its field, so none is claimed.
DOMAIN_BY_LABEL: dict[str, str] = {
    **dict.fromkeys(
        ("Verilog", "SystemVerilog", "VHDL"), "Electronics and hardware design"
    ),
    **dict.fromkeys(("SPICE", "KiCad"), "Electronic circuits"),
    **dict.fromkeys(("Arduino C++", "Assembly"), "Embedded systems"),
    "PLC structured text": "Industrial control",
    **dict.fromkeys(("MATLAB", "Modelica", "Fortran"), "Engineering analysis and simulation"),
    **dict.fromkeys(("R", "Stata", "SAS", "SPSS syntax", "Julia"), "Statistics and research"),
    **dict.fromkeys(("STEP", "IGES", "STL", "OBJ", "OpenSCAD"), "Mechanical design"),
    "G-code": "Manufacturing",
    "DXF": "Technical drawing",
    "IFC": "Civil engineering and architecture",
    "Jupyter notebook": "Data analysis",
    **dict.fromkeys(("Terraform", "Bicep"), "Cloud infrastructure"),
    "Process model": "Business processes",
    "Map data": "Mapping",
}


def classify(filename: str) -> Classification:
    """Classify one file by name. Pure and total: every input classifies."""
    base = posixpath.basename((filename or "").replace("\\", "/")).strip().lower()
    extension = posixpath.splitext(base)[1]
    if base.startswith(".env") and not base.endswith((".example", ".sample", ".template")):
        return _SECRET
    if base in _SECRET_NAMES or extension in _SECRET_EXTENSIONS:
        return _SECRET
    if base in SKIPPED_FILENAMES:
        return Classification(FAMILY_CONFIG, "Notice or lock file", None, SKIPPED_FILENAMES[base])
    if base in MANIFEST_FILENAMES or base.startswith("dockerfile"):
        # "Dockerfile.anything" is one label: the rest of the name is the candidate's.
        label = "dockerfile" if base.startswith("dockerfile") else base
        return Classification(FAMILY_MANIFEST, label, "manifest")
    if base in DOCUMENT_FILENAMES:
        return Classification(FAMILY_DOCUMENT, "Text", "text")
    if extension in FORMATS:
        return FORMATS[extension]
    return Classification(
        FAMILY_UNSUPPORTED, "Unknown", None, _NOT_READ_UNKNOWN
    )


def is_ignored_path(path: str) -> bool:
    """True when any directory on the path holds generated or dependency content."""
    segments = path.replace("\\", "/").lower().split("/")
    return any(segment in IGNORED_DIRECTORIES for segment in segments[:-1])


#: Folders that surround the work itself, read after it.
_AROUND_THE_WORK = frozenset(
    {"docs", "doc", "examples", "example", "scripts", "test", "tests", "__tests__", "third_party"}
)


def reading_order(path: str) -> tuple[int, str]:
    """What is read first when a project holds more than the limits allow: what
    it is, what it is built from, how it is run, then the work itself. Pure, so
    one project always gives one selection."""
    lowered = path.replace("\\", "/").lower()
    name = posixpath.basename(lowered)
    family = classify(path).family
    if name.split(".")[0] == "readme":
        return (0 if "/" not in lowered else 9, lowered)
    if family == FAMILY_MANIFEST:
        return (1, lowered)
    if is_ci_path(lowered):
        return (2, lowered)
    depth = min(lowered.count("/"), 4)
    if _AROUND_THE_WORK & set(lowered.split("/")[:-1]):
        depth += 4
    if family in {FAMILY_SOURCE, FAMILY_NOTEBOOK, FAMILY_CAD}:
        return (3 + depth, lowered)
    if family in {FAMILY_DOCUMENT, FAMILY_PRESENTATION, FAMILY_SPREADSHEET}:
        return (5 + depth, lowered)
    return (13, lowered)


def is_ci_path(path: str) -> bool:
    lowered = "/" + path.replace("\\", "/").lower()
    return (
        "/.github/workflows/" in lowered
        or "/.circleci/" in lowered
        or lowered.endswith((".gitlab-ci.yml", "/azure-pipelines.yml", "/jenkinsfile"))
    )
