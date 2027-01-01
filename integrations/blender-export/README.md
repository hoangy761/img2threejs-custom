# blender-export

Turns the finished procedural model into `model.glb` and a `.blend` file through the base `--target` socket.

## Setup, once per machine

```bash
python3 integrations/blender-export/install.py
```

This writes outside the repository: a link at `~/.img2/plugins/blender-export` and one row in `~/.img2/plugins.json`
(or under `$IMG2_HOME`). Other plugins are left alone.

Needs Node, `three` and `esbuild` in the workspace (`npm install three esbuild`) and, for `blend`, Blender.
Blender is found through `.img2threejs/export.json`, then `PATH`, then `/Applications/Blender.app`. Without Blender,
use `--target glb`.

## Settings, only when the defaults do not fit

`.img2threejs/export.json` in the workspace; every key is optional:

```json
{ "entry": "src/createObjectModel.ts", "factory": "createChairModel", "blender": "/path/to/Blender" }
```

## What is checked

- The GLB is read back and must hold every visible mesh.
- The `.blend` is saved, reopened, and compared with the model: number of meshes, names, and size after the change from
  Y-up to Z-up.

## What is not in the file

- Procedural textures: they need a browser canvas. Colors, roughness and metalness are kept. The report counts the
  textures that were dropped.
- Instancing: each instance becomes its own object.
- Any check of how the model looks.

Tests run a real export when `IMG2_EXPORT_NODE_MODULES` names a `node_modules` with `three` and `esbuild`; otherwise
they are skipped.
