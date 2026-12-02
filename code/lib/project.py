"""Repository path helpers: the single way project code locates files.

The repository root is the nearest ancestor of this file that contains
``AGENTS.md``. All paths are returned as ``pathlib.Path`` objects built from
that root, so no script needs parent-directory arithmetic or hard-coded prefixes.

Functions
---------
root()               repository root
path(*parts)         root / parts
data_raw(*parts)     root / "data" / "raw" / parts
data_derived(*parts) root / "data" / "derived" / parts
output(*parts)       root / "output" / parts

Inputs/outputs: none (no file is read or written; no network access).

Bootstrap block
---------------
Every script under ``code/`` (outside ``code/lib/``) starts, after its module
docstring, with this three-line block, which finds the nearest ``code/lib``
by walking up from the script and puts it on ``sys.path``:

    import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
    sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                                if (p / "code" / "lib" / "project.py").is_file())))

Library modules in ``code/lib/`` import each other directly and never need it.
"""

from functools import lru_cache
import hashlib
from pathlib import Path

ROOT_MARKER = "AGENTS.md"


@lru_cache(maxsize=1)
def root() -> Path:
    """Return the repository root (nearest ancestor holding AGENTS.md)."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ROOT_MARKER).is_file():
            return parent
    raise FileNotFoundError(
        f"Could not find {ROOT_MARKER} in any parent of {here}; "
        "project.root() needs it to locate the repository."
    )


def path(*parts) -> Path:
    """Return root() joined with ``parts``."""
    return root().joinpath(*parts)


def data_raw(*parts) -> Path:
    """Return a path under data/raw/ (source copies and caches)."""
    return path("data", "raw", *parts)


def data_derived(*parts) -> Path:
    """Return a path under data/derived/ (cleaned, linked, intermediate data)."""
    return path("data", "derived", *parts)


def output(*parts) -> Path:
    """Return a path under output/ (generated figures, tables, reports)."""
    return path("output", *parts)


def digest(file_path) -> str:
    """Return the hex SHA-256 digest of a file."""
    return hashlib.sha256(Path(file_path).read_bytes()).hexdigest()
