"""The bundled print companion: routed on request, self-contained, and still able to cut and check."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "skills" / "split-print-kit"
SCRIPTS = KIT / "scripts"
LINK = re.compile(r"\]\((?!https?:)([^)#\s]+)")
PACKAGES = ("numpy", "trimesh", "manifold3d", "networkx", "scipy")
PYTHON = os.environ.get("IMG2_PRINT_PYTHON") or (
    sys.executable if all(importlib.util.find_spec(name) for name in PACKAGES) else "")


class SplitPrintKitDocsTest(unittest.TestCase):
    def test_routes_reach_the_companion(self) -> None:
        guide = ROOT / "grimoire/readiness/part_separation.md"
        self.assertIn("(../../skills/split-print-kit/SKILL.md)", guide.read_text(encoding="utf-8"))
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(grimoire/readiness/part_separation.md)", skill)
        self.assertIn("only on request", skill)

    def test_every_reference_is_linked_and_every_link_resolves(self) -> None:
        pages = [KIT / "SKILL.md", *sorted((KIT / "references").glob("*.md"))]
        linked = set()
        for page in pages:
            for target in LINK.findall(page.read_text(encoding="utf-8")):
                path = (page.parent / target).resolve()
                self.assertTrue(path.exists(), f"{page.name} -> {target}")
                self.assertTrue(path.is_relative_to(KIT), f"{page.name} links outside the skill: {target}")
                linked.add(path)
        self.assertEqual({p.resolve() for p in (KIT / "references").iterdir()} - linked, set())

    def test_no_machine_paths(self) -> None:
        for page in [p for p in KIT.rglob("*") if p.suffix in {".md", ".py", ".yaml", ".json"}]:
            self.assertNotRegex(page.read_text(encoding="utf-8"), r"/Users/|/home/|/private/", page.name)


@unittest.skipUnless(PYTHON, "set IMG2_PRINT_PYTHON to a Python with skills/split-print-kit/scripts/requirements.txt")
class SplitPrintKitRunTest(unittest.TestCase):
    def run_script(self, *args: object) -> subprocess.CompletedProcess:
        return subprocess.run([PYTHON, "-B", *map(str, args)], capture_output=True, text=True, timeout=120,
                              env={**os.environ, "PYTHONPATH": str(SCRIPTS)})

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.kit = Path(cls.temp.name) / "kit"
        stock = Path(cls.temp.name) / "stock.stl"
        made = subprocess.run([PYTHON, "-B", "-c", "import sys, trimesh; trimesh.creation.box((20, 20, 40)).export(sys.argv[1])",
                               str(stock)], capture_output=True, text=True)
        assert made.returncode == 0, made.stderr
        split = subprocess.run([PYTHON, "-B", str(SCRIPTS / "printkit.py"), "split", str(stock), "--center", "0", "0", "0",
                                "--axis", "0", "0", "1", "--size", "6", "5", "7", "--out", str(cls.kit)],
                               capture_output=True, text=True)
        assert split.returncode == 0, split.stderr

    def test_split_kit_passes_the_audit(self) -> None:
        result = self.run_script(SCRIPTS / "audit.py", self.kit, "--step", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS 2 single solids", result.stdout)

    def test_overlap_and_blocked_path_fail(self) -> None:
        data = json.loads((self.kit / "parts.json").read_text())
        for name, change in (("overlap", lambda d: d["parts"][1]["origin"].__setitem__(2, d["parts"][1]["origin"][2] - 1)),
                             ("sideways", lambda d: d["joints"][0].__setitem__("axis", [1, 0, 0]))):
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                bad = json.loads(json.dumps(data))
                change(bad)
                (Path(folder) / "parts.json").write_text(json.dumps(bad))
                (Path(folder) / "STL").symlink_to(self.kit / "STL", target_is_directory=True)
                result = self.run_script(SCRIPTS / "audit.py", folder, "--step", "1")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("1 collision(s)", result.stderr)
                self.assertIn("01_Pin with 02_Socket", result.stderr)

    def test_every_colliding_pair_is_listed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            code = ("import json,sys,trimesh; from pathlib import Path; o=Path(sys.argv[1]); (o/'STL').mkdir()\n"
                    "for n in 'ABC': trimesh.creation.box((10,10,10)).apply_translation((0,0,5)).export(o/'STL'/(n+'.stl'))\n"
                    "(o/'parts.json').write_text(json.dumps(dict(parts=[dict(name=n,origin=[0,0,4*i]) for i,n in enumerate('ABC')],"
                    "joints=[],steps=[['A','B'],['B','C']])))")
            self.assertEqual(self.run_script("-c", code, folder).returncode, 0)
            result = self.run_script(SCRIPTS / "audit.py", folder)
            self.assertIn("3 collision(s) in the assembled pose", result.stderr)

    def test_measure_uses_any_turn_that_fits(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            code = ("import json,sys,trimesh; from pathlib import Path; o=Path(sys.argv[1]); (o/'STL').mkdir()\n"
                    "trimesh.creation.box((100,20,10)).apply_translation((0,0,5)).export(o/'STL'/'A.stl')\n"
                    "(o/'parts.json').write_text(json.dumps(dict(parts=[dict(name='A',origin=[0,0,0])])))")
            self.assertEqual(self.run_script("-c", code, folder).returncode, 0)
            script = SCRIPTS / "measure.py"
            fits = self.run_script(script, folder, "--bed", "101", "21", "11", "--samples", "50")
            self.assertEqual(fits.returncode, 0, fits.stderr)
            self.assertIn("centre of mass [0.0, 0.0, 5.0]", fits.stdout)
            small = self.run_script(script, folder, "--bed", "80", "80", "11", "--samples", "50")
            self.assertEqual(small.returncode, 1)
            self.assertIn("do not fit", small.stderr)


if __name__ == "__main__":
    unittest.main()
