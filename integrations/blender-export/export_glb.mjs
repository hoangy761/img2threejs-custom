#!/usr/bin/env node
// Bundle the workspace's factory with its own esbuild and three, build the model in Node, write a GLB.
import { mkdtempSync, readFileSync, rmSync, writeFileSync, existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [workspace, entry, factoryName, glbPath, reportPath] = process.argv.slice(2);
const DRAWABLE = o => o.isMesh || o.isLine || o.isPoints;

// GLTFExporter reads blobs through FileReader, which Node does not have.
globalThis.FileReader ??= class {
  readAsArrayBuffer(blob) { blob.arrayBuffer().then(buffer => { this.result = buffer; this.onloadend(); }); }
};

async function load() {
  const entryPath = resolve(workspace, entry);
  if (!existsSync(entryPath)) throw new Error(`model source does not exist: ${entry}`);
  const local = createRequire(join(workspace, 'package.json'));
  let esbuild;
  try { esbuild = local('esbuild'); local.resolve('three'); } catch (error) {
    throw new Error(`the workspace needs three and esbuild installed (npm install three esbuild): ${error.message}`);
  }
  const temp = mkdtempSync(join(tmpdir(), 'img2-blender-export-'));
  try {
    const outfile = join(temp, 'model.mjs');
    await esbuild.build({
      stdin: {
        contents: `export * as THREE from 'three';
export { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
export * as source from ${JSON.stringify(entryPath)};`,
        resolveDir: resolve(workspace),
      },
      bundle: true, platform: 'node', format: 'esm', outfile, logLevel: 'silent',
    });
    return await import(pathToFileURL(outfile).href);
  } finally {
    rmSync(temp, { recursive: true, force: true });
  }
}

function pickFactory(source) {
  if (factoryName) {
    if (typeof source[factoryName] !== 'function') throw new Error(`${entry} exports no function ${factoryName}`);
    return source[factoryName];
  }
  const names = Object.keys(source).filter(name => /^create\w*Model$/.test(name) && typeof source[name] === 'function');
  if (names.length !== 1) {
    throw new Error(`${entry} must export exactly one create...Model function, found ${names.length}: ${names.join(', ')}; `
      + 'set "factory" in .img2threejs/export.json');
  }
  return source[names[0]];
}

/** Blender has no use for instancing here, and one object per part is what a reviewer selects. */
function expandInstances(THREE, model) {
  const clusters = [];
  model.traverse(o => { if (o.isInstancedMesh) clusters.push(o); });
  for (const cluster of clusters) {
    const group = new THREE.Group();
    group.name = cluster.name;
    group.visible = cluster.visible;
    group.position.copy(cluster.position);
    group.quaternion.copy(cluster.quaternion);
    group.scale.copy(cluster.scale);
    for (let i = 0; i < cluster.count; i++) {
      let material = cluster.material;
      if (cluster.instanceColor && !Array.isArray(material)) {
        const tint = new THREE.Color();
        cluster.getColorAt(i, tint);
        material = material.clone();
        material.color.multiply(tint);
      }
      const mesh = new THREE.Mesh(cluster.geometry, material);
      mesh.name = `${cluster.name || 'instance'}-${i + 1}`;
      cluster.getMatrixAt(i, mesh.matrix);
      mesh.matrix.decompose(mesh.position, mesh.quaternion, mesh.scale);
      group.add(mesh);
    }
    group.add(...[...cluster.children]);
    cluster.parent.add(group);
    cluster.removeFromParent();
  }
  return clusters.length;
}

/** Node has no canvas to encode an image with, so texture maps are removed and counted. */
function dropTextures(model) {
  const dropped = new Set(), seen = new Set();
  model.traverse(o => {
    for (const material of [o.material ?? []].flat()) {
      if (seen.has(material)) continue;
      seen.add(material);
      for (const [key, value] of Object.entries(material)) {
        if (value?.isTexture) { dropped.add(value.uuid); material[key] = null; }
      }
    }
  });
  return dropped.size;
}

function nameParts(model) {
  for (const [id, node] of Object.entries(model.userData?.sculptRuntime?.nodes ?? {})) {
    if (node?.isObject3D && !node.name) node.name = id;
  }
  const used = new Set();
  model.traverse(o => {
    const base = o.name || (DRAWABLE(o) ? `${o.parent?.name || 'part'}-mesh` : o.type);
    let name = base;
    for (let n = 2; used.has(name); n++) name = `${base}-${n}`;
    used.add(name);
    o.name = name;
    // Runtime handles hold references back into the scene and cannot be written as extras.
    o.userData = {};
  });
}

try {
  const { THREE, GLTFExporter, source } = await load();
  const built = await pickFactory(source)();
  const model = built?.isObject3D ? built : [built?.root, built?.model, built?.group].find(o => o?.isObject3D);
  if (!model) throw new Error('the factory did not return a THREE.Object3D');
  const instancedClusters = expandInstances(THREE, model);
  const texturesDropped = dropTextures(model);
  nameParts(model);
  model.updateMatrixWorld(true);

  const objects = [];
  let triangles = 0;
  const box = new THREE.Box3();
  model.traverseVisible(o => {
    if (!DRAWABLE(o) || !o.geometry?.getAttribute('position')?.count) return;
    objects.push(o.name);
    if (o.isMesh) triangles += (o.geometry.index?.count ?? o.geometry.getAttribute('position').count) / 3;
    const position = o.geometry.getAttribute('position'), point = new THREE.Vector3();
    for (let i = 0; i < position.count; i++) box.expandByPoint(point.fromBufferAttribute(position, i).applyMatrix4(o.matrixWorld));
  });
  if (!objects.length) throw new Error('the model has no visible geometry');
  if (![...box.min.toArray(), ...box.max.toArray()].every(Number.isFinite)) throw new Error('the model has non-finite vertices');

  const glb = Buffer.from(await new GLTFExporter().parseAsync(model, { binary: true, onlyVisible: true }));
  writeFileSync(glbPath, glb);
  // Read the file back: the exporter skips what it cannot write.
  const saved = readFileSync(glbPath);
  const document = JSON.parse(saved.subarray(20, 20 + saved.readUInt32LE(12)).toString('utf8'));
  const written = document.nodes.filter(node => node.mesh !== undefined).length;
  if (written !== objects.length) throw new Error(`the GLB holds ${written} of ${objects.length} mesh objects`);

  writeFileSync(reportPath, `${JSON.stringify({
    entry, objects, meshObjects: objects.length, triangles, instancedClusters, texturesDropped,
    proceduralTextures: 'not exported: they need a browser canvas; colors, roughness and metalness are kept',
    boundsThreejs: { min: box.min.toArray(), max: box.max.toArray() },
  }, null, 2)}\n`);
} catch (error) {
  process.stderr.write(`${error.message}\n`);
  process.exitCode = 1;
}
