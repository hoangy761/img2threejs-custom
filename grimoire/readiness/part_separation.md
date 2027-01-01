# Part Separation

Read this when the user wants a finished model divided: moving parts, an exploded view, swappable
modules or a physical print kit. It decides **where** to divide; the linked documents own the rest.
It adds no gate, schema or default step, and never runs unless the user asks for separated parts.

## The purpose sets the part list

| Purpose | One part is | Needs | Continue with |
|---|---|---|---|
| Animate or rig | one rigid segment | pivot on the real axis, parent, angle limits | [animation](animation_contract.md), [rigging](procedural_rigging_contract.md) |
| Exploded view | one thing a person would take off | direction, layer order, group | [Exploded view](#exploded-view) |
| Swap modules | one interchangeable unit | identical mating face, origin and socket | [attachment](joint_attachment.md) |
| Print and assemble | one closed solid | key, clearance, insertion path, printer volume | [Print kit](#print-kit) |

Do not reuse one list for another purpose unchecked. A forearm is one rigid segment for a rig but
may be three printed parts; a screw is a part in an exploded view and never one in a print kit.

## Test every cut

Divide where the real object would come apart. A cut needs at least one reason: a real joint or
seam, a change of colour or material, a part that moves, or (print only) size, support or paint
access. It must also be hidden in a gap, under a lip or on a colour boundary. A print cut must
additionally slide out along one straight direction and leave enough material for a key.

Merge a part that has no reason of its own. Avoid cutting across a large visible flat, a tube or
the middle of a limb. Record what the image shows and label hidden seams `inferred`.

Separable nodes do not make a flat model three-dimensional: see the
[Glock record](../build/geometry_patterns.md#failure-record-glock-18-ghost-protocol--separable-parts-still-25d-2026-07).

## Pivots

- Hinge: on the pin centre, one axis aligned to the pin. Ball: at the ball centre.
- Chain or tail: one pivot per link, each the child of the previous one.
- Piston: barrel and rod each pivot at their own pin and aim at the other
  ([two ends](../build/mechanical_design.md#pistons-and-hoses-have-two-ends)).
- Move every joint through its full range, not only the end poses, and look for parts that
  intersect or leave their socket.

## Exploded view

- Store the offset beside the assembled position; do not bake it into geometry. Zero must restore
  the assembled model exactly.
- Move each part along the direction it is really removed. Outer layers travel further than inner
  ones on the same axis. Children move with their group before they separate from it.
- Keep connected parts on one line and check from the delivery camera that none hides another.

## Print kit

The companion skill [split-print-kit](../../skills/split-print-kit/SKILL.md) (written in Vietnamese)
cuts keyed parts, keeps paint labels and checks the exported STL files, including the insertion
path. It has its own Python requirements and is not part of the Three.js build.

1. Finish and accept the model first. A print kit is not evidence for any gate here.
2. Export it with [blender-export](../../integrations/blender-export/README.md). Procedural textures
   are dropped and material names kept. Relief that exists only in a texture or shader will not print.
3. Choose the final height, convert to millimetres and only then set clearances. The visual gaps in
   [mechanical fits](../build/mechanical_fits.md) are not print tolerances.
4. Display meshes are often open or overlapping shells. Close and join them per part before cutting.
5. Follow the companion skill. Report "checked in software, not printed" until someone prints it.
