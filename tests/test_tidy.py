"""Nothing is imported in backend/ that the file does not use.

An unused import is a line to read and a module to load for nothing. Twelve
had gathered. A line marked `# noqa` is left alone (an import done for what
it sets up), and so are the names in KEPT, which other code reads from the
module.
"""

import ast
import unittest
import unittest.mock
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
KEPT = {("income.py", "DATA_DIR")}        # tests/test_desktop.py reads income.DATA_DIR


def unused_imports(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    tree = ast.parse(source)
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used |= {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
             and n.value.isidentifier()}                          # names in __all__ and in "quoted" type hints
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)) or "noqa" in lines[node.lineno - 1]:
            continue
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            continue
        for alias in node.names:
            name = (alias.asname or alias.name).split(".")[0]
            if name != "*" and name not in used and (path.name, name) not in KEPT:
                out.append(f"{path.relative_to(BACKEND.parent).as_posix()}:{node.lineno}: {name}")
    return out


class TidyTest(unittest.TestCase):
    def test_no_unused_imports(self):
        found = [hit for path in sorted(BACKEND.rglob("*.py")) for hit in unused_imports(path)]
        self.assertEqual(found, [])

    def test_the_check_sees_an_unused_import(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.py"
            p.write_text("import os\nimport re\nimport json  # noqa: F401\nfrom a import b as c, d\nprint(re, d)\n",
                         encoding="utf-8")
            with unittest.mock.patch(f"{__name__}.BACKEND", Path(tmp)):
                self.assertEqual([hit.split("/")[-1] for hit in unused_imports(p)], ["x.py:1: os", "x.py:4: c"])


if __name__ == "__main__":
    unittest.main()
