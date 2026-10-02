"""
Repository hygiene checks for the code/ layout and documentation.

Fails when:
- a code file sits directly in code/ (only README.md belongs there);
- a folder under code/ (except __pycache__ and prompts/) lacks README.md, or its
  README file table (a Markdown table whose first header cell is "File", names in
  backticks) disagrees with the files present (code/README.md lists every file
  recursively; other READMEs list their direct files and subfolders, with
  subfolders written as "name/"; a prompts/ folder is one row);
- a .py file lacks a module docstring, or an entry point (has a __main__ guard)
  has no "Usage:" line in its docstring;
- a code/lib/ file has a __main__ guard or uses argparse;
- a .py file uses parent-directory path arithmetic, sys.path.append, or quoted
  repository-relative path literals (code/, results/, data/, output/);
- a file over 800 lines lacks a "# hygiene: long-file <reason>" comment;
- a file or folder under code/ has an experiment-style name (exp<N>, _v<N>, stage<N>_);
- a tracked file under notes/ is not Markdown;
- two files under code/ share a basename (README.md and __init__.py excepted);
- a README command (".venv/bin/python <path>" or "python <path>") names a missing file.

Inputs:  the repository tree (via code/lib/project.py) and `git ls-files notes`.
Outputs: none. Network: none.

Usage: .venv/bin/python -m unittest discover -s code/tests -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import ast
import re
import shutil
import subprocess
import unittest
from collections import defaultdict

import project

ROOT = project.root()
CODE = ROOT / "code"
SKIP_DIRS = {"__pycache__"}
COLLAPSED_DIRS = {"prompts"}  # listed as one row; their files are not tabled
IGNORED_FILES = {".DS_Store"}
MAX_LINES = 800
LONG_FILE_MARK = "# hygiene: long-file"

MAIN_GUARD = re.compile(r"""^\s*if\s+__name__\s*==\s*['"]__main__['"]\s*:""", re.M)
ARGPARSE = re.compile(r"^\s*(import argparse|from argparse import)", re.M)
PARENT_ARITH = re.compile(r"\.\.[/\\]\.\.|['\"]\.\.[/\\]?['\"]|parents\[\d+\]")
SYS_PATH_APPEND = re.compile(r"sys\.path\.append\(")
QUOTED_REPO_PATH = re.compile(r"""['"](?:code|results|data|output)/""")
EXPERIMENT_NAME = re.compile(r"exp\d+|_v\d+|stage\d_", re.I)
README_COMMAND = re.compile(r"(?:\.venv/bin/)?python3?(?:\.\d+)?\s+(?!-)([\w./-]+\.py)\b")


def walk_dirs(base):
    """Yield base and every folder below it, skipping caches and collapsed dirs."""
    yield base
    for d in sorted(p for p in base.rglob("*") if p.is_dir()):
        rel = d.relative_to(base).parts
        if any(part in SKIP_DIRS or part in COLLAPSED_DIRS for part in rel):
            continue
        yield d


def code_files():
    """Every file under code/ outside caches (collapsed folders included)."""
    for p in sorted(CODE.rglob("*")):
        if p.is_file() and p.name not in IGNORED_FILES and not SKIP_DIRS & set(p.parts):
            yield p


def py_files():
    return [p for p in code_files() if p.suffix == ".py"]


def readme_table(readme):
    """Return the backticked names in the first column of README tables headed "File"."""
    names = []
    in_table = in_file_table = False
    for line in readme.read_text(encoding="utf-8").splitlines():
        if not line.lstrip().startswith("|"):
            in_table = in_file_table = False
            continue
        first = line.strip().strip("|").split("|")[0].strip()
        if not in_table:  # header row
            in_table, in_file_table = True, first.lower() == "file"
            continue
        if not in_file_table:
            continue
        m = re.search(r"`([^`]+)`", first)
        if m:
            names.append(m.group(1))
    return names


def expected_entries(folder):
    """Entries a folder's README must table."""
    if folder == CODE:
        entries = set()
        for p in code_files():
            rel = p.relative_to(CODE)
            if p.name == "README.md":
                continue
            collapsed = [i for i, part in enumerate(rel.parts[:-1]) if part in COLLAPSED_DIRS]
            if collapsed:
                entries.add("/".join(rel.parts[: collapsed[0] + 1]) + "/")
            else:
                entries.add(rel.as_posix())
        return entries
    entries = set()
    for p in folder.iterdir():
        if p.name in IGNORED_FILES or p.name == "README.md" or p.name in SKIP_DIRS:
            continue
        entries.add(p.name + "/" if p.is_dir() else p.name)
    return entries


class RepoHygieneTest(unittest.TestCase):

    def test_no_code_files_directly_in_code(self):
        stray = [p.name for p in CODE.iterdir()
                 if p.is_file() and p.name not in IGNORED_FILES and p.name != "README.md"]
        self.assertEqual(stray, [], "files directly in code/")

    def test_every_folder_has_matching_readme(self):
        problems = []
        for folder in walk_dirs(CODE):
            rel = folder.relative_to(ROOT).as_posix()
            readme = folder / "README.md"
            if not readme.is_file():
                problems.append(f"{rel}: missing README.md")
                continue
            listed = readme_table(readme)
            dupes = sorted({n for n in listed if listed.count(n) > 1})
            expected = expected_entries(folder)
            missing = sorted(expected - set(listed))
            extra = sorted(set(listed) - expected)
            if missing or extra or dupes:
                problems.append(f"{rel}/README.md: not listed {missing}; listed but absent {extra}; "
                                f"duplicated {dupes}")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_docstrings_and_usage(self):
        problems = []
        for p in py_files():
            rel = p.relative_to(ROOT).as_posix()
            src = p.read_text(encoding="utf-8")
            doc = ast.get_docstring(ast.parse(src))
            if not doc:
                problems.append(f"{rel}: no module docstring")
                continue
            if MAIN_GUARD.search(src) and "Usage:" not in doc:
                problems.append(f"{rel}: entry point without 'Usage:' in its docstring")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_lib_modules_are_libraries(self):
        problems = []
        for p in (CODE / "lib").glob("*.py"):
            src = p.read_text(encoding="utf-8")
            if MAIN_GUARD.search(src):
                problems.append(f"{p.name}: __main__ guard in a library")
            if ARGPARSE.search(src):
                problems.append(f"{p.name}: argparse in a library")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_no_path_hacks(self):
        problems = []
        for p in py_files():
            rel = p.relative_to(ROOT).as_posix()
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                for name, pattern in (("parent-path arithmetic", PARENT_ARITH),
                                      ("sys.path.append", SYS_PATH_APPEND),
                                      ("quoted repo path literal", QUOTED_REPO_PATH)):
                    if pattern.search(line):
                        problems.append(f"{rel}:{n}: {name}: {line.strip()}")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_long_files_are_marked(self):
        problems = []
        for p in code_files():
            if p.suffix not in {".py", ".R", ".sh"}:
                continue
            src = p.read_text(encoding="utf-8")
            if src.count("\n") + 1 > MAX_LINES and LONG_FILE_MARK not in src:
                problems.append(f"{p.relative_to(ROOT).as_posix()}: over {MAX_LINES} lines without "
                                f"'{LONG_FILE_MARK} <reason>'")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_no_experiment_names(self):
        bad = sorted({p.relative_to(ROOT).as_posix() for p in CODE.rglob("*")
                      if EXPERIMENT_NAME.search(p.name) and not SKIP_DIRS & set(p.parts)})
        self.assertEqual(bad, [], "experiment-style names under code/")

    def test_notes_tracks_markdown_only(self):
        if shutil.which("git") is None:
            self.skipTest("git not available")
        out = subprocess.run(["git", "ls-files", "notes"], cwd=ROOT, capture_output=True, text=True)
        if out.returncode != 0:
            self.skipTest("not a git checkout")
        bad = [f for f in out.stdout.splitlines() if f and not f.endswith(".md")]
        self.assertEqual(bad, [], "tracked non-Markdown files under notes/")

    def test_unique_basenames(self):
        seen = defaultdict(list)
        for p in code_files():
            if p.name in {"README.md", "__init__.py"}:
                continue
            seen[p.name].append(p.relative_to(ROOT).as_posix())
        dupes = {k: v for k, v in seen.items() if len(v) > 1}
        self.assertEqual(dupes, {}, "duplicate basenames under code/")

    def test_readme_commands_point_at_files(self):
        readmes = [p for p in ROOT.rglob("README.md")
                   if not {"data", "literature", ".venv", "venv", ".git"} & set(p.relative_to(ROOT).parts)]
        problems = []
        for readme in readmes:
            for n, line in enumerate(readme.read_text(encoding="utf-8").splitlines(), 1):
                for target in README_COMMAND.findall(line):
                    if not (ROOT / target).is_file():
                        problems.append(f"{readme.relative_to(ROOT).as_posix()}:{n}: {target} not found")
        self.assertEqual(problems, [], "\n".join(problems))


if __name__ == "__main__":
    unittest.main()
