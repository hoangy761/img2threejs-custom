"""The bundled exporter: registration never touches other plugins, and a real .blend survives reopening."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "integrations/blender-export"
sys.path.insert(0, str(ROOT / "forge/_shared"))

import targets  # noqa: E402


def load(name):
    module_spec = importlib.util.spec_from_file_location(f"blender_export_{name}", PLUGIN / f"{name}.py")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def node_modules():
    """A node_modules that holds three and esbuild; the repository itself installs neither."""
    named = os.environ.get("IMG2_EXPORT_NODE_MODULES")
    showcase = os.environ.get("IMG2THREEJS_SHOWCASE_ROOT")
    for folder in (named, showcase and str(Path(showcase) / "node_modules"), str(ROOT / "node_modules")):
        if folder and all((Path(folder) / name).is_dir() for name in ("three", "esbuild")):
            return Path(folder)
    return None


class Install(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)
        self.install = load("install").install

    def test_both_targets_resolve_after_registration(self):
        self.install(self.home)
        self.install(self.home)
        rows = json.loads((self.home / "plugins.json").read_text(encoding="utf-8"))["plugins"]
        self.assertEqual([row["id"] for row in rows], ["blender-export"])
        for kind in ("glb", "blend"):
            self.assertEqual(targets.resolve_target(kind, home=self.home).plugin_id, "blender-export")

    def test_other_plugins_are_left_alone(self):
        other = {"id": "someone-else", "resolvedSha": "abc"}
        (self.home / "plugins.json").write_text(json.dumps({"plugins": [other], "extra": 1}), encoding="utf-8")
        self.install(self.home)
        document = json.loads((self.home / "plugins.json").read_text(encoding="utf-8"))
        self.assertEqual((document["plugins"][0], document["extra"]), (other, 1))

    def test_a_foreign_folder_or_registry_is_refused(self):
        folder = self.home / "plugins/blender-export"
        folder.mkdir(parents=True)
        (folder / "mine.txt").write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "nothing was changed"):
            self.install(self.home)
        self.assertTrue((folder / "mine.txt").is_file())
        self.assertFalse((self.home / "plugins.json").exists())


class Settings(unittest.TestCase):
    def test_a_wrong_blender_path_is_named(self):
        export = load("export")
        with self.assertRaisesRegex(export.ExportError, "configured Blender does not exist"):
            export.find_blender("/no/such/blender")


@unittest.skipUnless(shutil.which("node") and node_modules(),
                     "needs node, three and esbuild (set IMG2_EXPORT_NODE_MODULES)")
class RealExport(unittest.TestCase):
    SOURCE = """
import * as THREE from 'three';
export function createCrateModel() {
  const root = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(2, 1, 1), new THREE.MeshStandardMaterial({ color: 0x336699 }));
  body.name = 'body';
  const bolts = new THREE.InstancedMesh(new THREE.BoxGeometry(0.1, 0.1, 0.1), new THREE.MeshStandardMaterial(), 3);
  bolts.name = 'bolts';
  for (let i = 0; i < 3; i++) bolts.setMatrixAt(i, new THREE.Matrix4().makeTranslation(i * 0.5, 2, 0));
  const hidden = new THREE.Mesh(new THREE.BoxGeometry(9, 9, 9), new THREE.MeshStandardMaterial());
  hidden.visible = false;
  root.add(body, bolts, hidden);
  return root;
}
"""

    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, True)
        (self.work / "src").mkdir()
        (self.work / "package.json").write_text('{"type":"module"}', encoding="utf-8")
        (self.work / "node_modules").symlink_to(node_modules(), target_is_directory=True)
        self.source = self.work / "src/createObjectModel.ts"
        self.source.write_text(self.SOURCE, encoding="utf-8")

    def export(self, kind):
        return subprocess.run([sys.executable, str(PLUGIN / "export.py"), "--kind", kind, "--spec", "spec.json",
                               "--workspace", str(self.work)], capture_output=True, text=True)

    def test_glb_holds_every_visible_part_and_every_instance(self):
        result = self.export("glb")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["objects"], ["body", "bolts-1", "bolts-2", "bolts-3"])
        self.assertEqual(report["instancedClusters"], 1)
        self.assertAlmostEqual(report["boundsThreejs"]["max"][1], 2.05, places=5)

    def test_an_ambiguous_or_empty_model_fails(self):
        self.source.write_text(self.SOURCE + "\nexport function createOtherModel() { return createCrateModel(); }",
                               encoding="utf-8")
        self.assertIn("exactly one", self.export("glb").stderr)
        self.source.write_text("import * as THREE from 'three';\nexport const createEmptyModel = () => new THREE.Group();",
                               encoding="utf-8")
        self.assertIn("no visible geometry", self.export("glb").stderr)

    def test_the_blend_is_checked_after_reopening(self):
        export = load("export")
        try:
            export.find_blender(None)
        except export.ExportError as error:
            self.skipTest(str(error))
        result = self.export("blend")
        self.assertEqual(result.returncode, 0, result.stderr)
        # Blender is Z-up: the bolts above the body are above it in Z.
        self.assertAlmostEqual(json.loads(result.stdout)["boundsBlender"]["max"][2], 2.05, places=4)


if __name__ == "__main__":
    unittest.main()
