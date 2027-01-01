# Questions, export and user review

For the generic profile. The user decides twice: when the input is not enough, and when the export is ready.

## When the input is not enough

Record the suitability verdict in the format of the
[validation rubric](../intake/validation_rubric.md#record-the-verdict). A `reject`, or a missing item with
`"required": true`, turns into questions by itself when the step is marked. At any later point:

```bash
python3 forge/state.py ask --question "WHAT IS MISSING|WHY IT MATTERS|WHAT TO SEND"
python3 forge/state.py answer --text "<the user's words>" [--image rear.png] [--replace-reference]
```

- Ask for at most five things, only what changes the model, and say what to send. End the question with `|optional`
  when an assumption would do; if the user has nothing more, record the assumption and continue.
- `next.py` prints `WAIT` and exits 3 until `answer` runs. Never answer for the user.
- A new image goes through admission and suitability again; earlier images do not. After two rounds without what is
  needed the run stops with `input-insufficient`.
- A review recorded as `request-input` asks its `--mismatches` the same way and uses no correction.

## Limits and reopening

`--max-per-pass N` allows N corrections; asking for one more stops the run. Then either export a draft, or, when the
user allows more: `python3 forge/state.py reopen --reason "<why>" --max-per-pass 4 --max-total 5`. Review history stays.

## Export

One-time setup and settings: [blender-export](../../integrations/blender-export/README.md).

```bash
python3 forge/stage3_build/emit_target.py --spec object-sculpt-spec.json --workspace . --target blend --export-dir exports
```

Each export is a new `exports/model-vN.blend`; earlier ones are never overwritten. A run stopped by its correction
limit can add `--draft`: the file comes with `model-vN.draft.json`, which lists what is still wrong. A draft completes
no step and can never be approved. The export is checked for part count, names, size and axes. That is not a check
of how it looks, and procedural textures are not in it.

## User review

Give the user the latest file and wait. Say which gates were not measured (`next.py` lists them as `NOT MEASURED`).

```bash
python3 forge/stage4_review/dev_review.py feedback --spec object-sculpt-spec.json \
  --item "PART|VIEW|WHAT IS WRONG|WHAT IS WANTED"
python3 forge/inspect_component.py object-sculpt-spec.json --component-id <id> --code src/createObjectModel.ts
python3 forge/stage4_review/dev_review.py resolve --spec object-sculpt-spec.json --id dev-1 \
  --spec-change "<what changed>" --tag proportion --cause "<why it was wrong>"
python3 forge/stage4_review/dev_review.py approve --spec object-sculpt-spec.json \
  --export exports/model-v2.blend --note "<the user's words>"
```

1. Record the feedback first, so that regenerating the code cannot lose it. Split a remark about several parts.
2. Change the spec, regenerate, and look at the named parts. Do not redo the other passes. A fix the spec cannot
   express goes in its own source file and is recorded with `--module`; point `.img2threejs/export.json` at the file
   that applies it.
3. Use `--tag preference` for a wish that was not a defect; it is not learned from.
4. Export again and ask again. User rounds are counted apart from the agent's own corrections and have no limit.

Run `approve` only when the user has said so, and quote them. The script checks that the file is the latest, is not a
draft, and matches the current spec and code. It cannot check who typed the command.

## Lessons

After approval: `python3 forge/lessons.py collect --spec object-sculpt-spec.json`. When `next.py` prints a `lessons:`
line, search with the object type and parts and apply what fits; record it with
`append_review.py --applied-lesson <id>`. Lessons are hints: the reference image and the user's request take
precedence. `lessons.py propose` prints possible skill changes. Never edit `SKILL.md`, `grimoire/` or `forge/` from a
lesson without the user's decision, and never propose lowering a gate. Details: [lessons](../../docs/lessons/README.md).

## Reading less

- Use `inspect_component.py` instead of reading the whole spec and factory for a fix to one part.
- The review contract stays marked as read while its files are unchanged. If your context was summarized and you no
  longer have it, run `python3 forge/state.py mark review-contract-read --status pending` and read it again.
