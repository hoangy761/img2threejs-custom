# Mechanical Design Rules

Use for robots, mecha, vehicles, engines and machine props, after the
[image analysis](../intake/image_analysis.md) and before authoring the spec. It covers what one
photo leaves open: how parts are carried, routed and arranged.

**The reference wins.** Proportion, placement, colour, density and asymmetry come from the image
wherever it shows them, even if a rule below disagrees. Use the rules for hidden regions (label the
result `inferred`) and for designs with no reference. The numbers are starting defaults for
appearance, not engineering limits or measurements. They add no gate and change no threshold;
build in the existing locked passes.

## Every part has a job and a carrier

Before authoring, list each macro and meso part:

| Part | Job | Carried by | Joint | Motion | Material |
|---|---|---|---|---|---|
| Forearm | load | elbow | hinge pin | 1 axis, 0-130° | painted steel |
| Arm piston | drives the elbow | upper arm **and** forearm | pin at each end | slide | plated steel |
| Oil hose | feeds the piston | pump **and** piston | collar at each end | flexes | rubber |

Jobs are load, motion, power, cooling, protection, control, or `decorative` when the image shows it
and no job is evident. If "Carried by" or "Joint" is empty for a visible part, find the contact in
the image or record it as unknown; do not delete the part. If it is empty for an invented part, do
not build it.

## Connections must look like connections

| Joint | Build at least |
|---|---|
| Bolted | A flange or lug, fasteners in a recess or on a washer, heads clear of the edge (hole centre about 1.5 diameters in) |
| Hinge | A pin on the pivot axis, a bearing or lug around it, a cap on each visible end |
| Ball | A ball held in a socket that wraps past its equator |
| Slide | A rail or cylinder with overlap left at full extension |
| Plugged hose | A collar or fitting, with the hose end inside it |
| Armour plate | Visible edge thickness, an even gap and a bracket or layer behind it |

- A bare sphere between two boxes is not a joint. Neither is a tube that stops in the air.
- Fixed parts may sink slightly into each other; cover the junction with a lip, washer or flange.
  Moving parts need a visible gap. Check travel under [hinge travel](mechanical_fits.md#hinge-travel).
- Never leave two faces in the same plane: they flicker. Sink or raise one of them.
- Behind an armour gap show structure or dark depth. Leave a view through only where the image does.
- A bevel can close a narrow slot or a louvre. Check small openings again after adding one.

## Pistons and hoses have two ends

`attachment` stores one parent and one contact, so a missing far end passes validation. Name both
sockets in the parts table and inspect both ends in a close-up. The
[attachment contract](../readiness/joint_attachment.md) still applies to the parent end.

**Piston.** Pin the barrel to one body and the rod to the other, on one shared axis, with the rod
thinner than the barrel. A single-stage piston cannot reach twice its closed length. Its line must
miss the joint centre, or it produces no turning force. Keep both lengths fixed and let them slide:
stretching one cylinder between the pins is wrong once the joint moves.

**Hose.** Leave each fitting along its axis, then bend. Start from a bend radius of about 3 outer
diameters unless the image shows a tighter one; below half a diameter the tube folds through itself.
Leave slack across a joint. Clamp long runs and keep neighbours parallel, in two or three sizes.

This Three.js helper solves both in one parent frame. It throws instead of drawing a kinked hose or
a rod pulled out of its barrel. It does not detect collisions with other parts.

```js
import * as THREE from 'three';
const Y = new THREE.Vector3(0, 1, 0);

// A socket's +Y points out of the surface.
export function addSocket(parent, name, position, normal) {
  const s = new THREE.Object3D();
  s.name = name;
  s.position.copy(position);
  s.quaternion.setFromUnitVectors(Y, normal.clone().normalize());
  parent.add(s);
  return s;
}

// Position and outward direction in the frame that will own the new mesh.
export function readSocket(socket, frame) {
  socket.updateWorldMatrix(true, false);
  frame.updateWorldMatrix(true, false);
  const m = frame.matrixWorld.clone().invert().multiply(socket.matrixWorld);
  return { pos: new THREE.Vector3().setFromMatrixPosition(m), dir: Y.clone().transformDirection(m) };
}

export function tightestBend(curve, steps = 200) {
  const [p0, p1, p2, p3] = [curve.v0, curve.v1, curve.v2, curve.v3];
  let least = Infinity, last = null;
  for (let i = 0; i <= steps; i++) {
    const t = i / steps, u = 1 - t;
    const d1 = new THREE.Vector3()
      .addScaledVector(p1.clone().sub(p0), 3 * u * u)
      .addScaledVector(p2.clone().sub(p1), 6 * u * t)
      .addScaledVector(p3.clone().sub(p2), 3 * t * t);
    const d2 = new THREE.Vector3()
      .addScaledVector(p2.clone().addScaledVector(p1, -2).add(p0), 6 * u)
      .addScaledVector(p3.clone().addScaledVector(p2, -2).add(p1), 6 * t);
    if (last && last.dot(d1) <= 0) return 0; // doubles back on itself
    last = d1;
    const turn = d1.clone().cross(d2).length();
    if (turn > 1e-12) least = Math.min(least, d1.length() ** 3 / turn);
  }
  return least;
}

// Shortest lead out of the fittings that respects minBend (default 3 outer diameters).
export function hoseCurve(a, b, frame, radius, minBend = radius * 6) {
  const A = readSocket(a, frame), B = readSocket(b, frame);
  const gap = A.pos.distanceTo(B.pos);
  for (let k = gap * 0.2; gap > 0 && k <= gap * 3; k += gap * 0.05) {
    const c = new THREE.CubicBezierCurve3(A.pos, A.pos.clone().addScaledVector(A.dir, k),
      B.pos.clone().addScaledVector(B.dir, k), B.pos);
    if (tightestBend(c) >= minBend) return c;
  }
  throw new Error(`hose ${a.name} -> ${b.name}: no curve bends at ${minBend} or wider`);
}

// barrel and rod: origin at their own pin, length along +Y, both direct children of frame.
export function posePiston(a, b, frame, barrel, rod, barrelLength, rodLength, overlap) {
  const A = readSocket(a, frame).pos, B = readSocket(b, frame).pos;
  const d = B.clone().sub(A), length = d.length();
  if (length < Math.max(barrelLength, rodLength) || length > barrelLength + rodLength - overlap)
    throw new Error(`piston ${a.name} -> ${b.name}: length ${length} is outside its stroke`);
  d.divideScalar(length);
  barrel.position.copy(A);
  barrel.quaternion.setFromUnitVectors(Y, d);
  rod.position.copy(B);
  rod.quaternion.setFromUnitVectors(Y, d.negate());
}
```

Call both again after the joint moves. For a hose, dispose of the old `TubeGeometry` before
replacing it. Keep `frame` and its ancestors uniformly scaled.

## Arrange detail

- **Three sizes.** Macro masses, meso assemblies, micro fasteners and lines, each roughly 3-5 times
  smaller than the last. Parts of similar size everywhere read as noise.
- **Rest areas.** Without evidence, keep about 70% of the surface calm. Group machinery where a
  machine needs it: joints, gaps in armour, neck, back and engine bay.
- **Layers, inside out:** frame, actuators, lines, shell, then lamps, labels and fasteners.
- **Clusters:** one large, two medium and a few small parts that serve one job. Do not copy one
  cluster across the model.
- **Do not mirror machinery by default.** Major masses are often symmetric while hoses, boxes and
  sensors differ. Inspect both sides; with one side visible, label the other `inferred`.
- **Align** edges, seams and fastener rows with the part that holds them. Continue a seam across
  neighbouring plates. No random rotations on machine parts.
- **Weight.** Load-bearing joints grow toward the body: hip over knee over ankle. For a standing
  pose keep the centre of mass over the feet.

## Finish that has a cause

- Break the edges the camera can see. Without evidence start at 0.5-2% of the part's size.
- Put chips on exposed edges and contact points, oil below joints and fittings, dust on upward
  faces, soot and heat tint near exhausts. Keep a working piston rod clean. The same bright wear
  on every edge reads as an outline drawing, not as metal.
- Change colour at a seam or part boundary, not in the middle of a face.
- Build a lamp as a housing, a lens and a source inside, unless the image shows a flat panel.
- Give neighbouring materials clearly different roughness. Bare metal needs an environment map or
  it renders black. For candy or anodized coats, [shading realism](../feedback/shading_realism.md)
  takes precedence over "metalness is only 0 or 1".
- With no reference only, start from about 60% main, 30% secondary and 10% accent colour, with the
  accent at the intended focal point. Never apply this split to a photographed object.

## Review questions

Along with the existing captures, look at a flat black silhouette, a greyscale copy, and close-ups
of each main joint and both ends of each main hose or piston. Then answer:

1. Where does the eye go first? Is that the focal point in the reference?
2. If this were built, what would fall off, jam or snap?
3. Which detail did you invent that could go and improve the likeness?
4. Is this a mass problem being hidden under more detail? If so, go back to the mass.

Turn each defect into a normal [self-correction](../review/self_correction.md) entry. These answers
do not approve a pass.
