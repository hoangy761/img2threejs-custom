# Lessons

Defects that came back, with the fix that worked. They are hints: the reference image and the user's request always win.

- `lessons.jsonl` is the full record, one lesson per line. Edit or delete a line whenever you disagree with it.
- `search.jsonl` is generated from the `confirmed` lessons for local search. Do not edit it; run
  `python3 forge/lessons.py rebuild` after changing `lessons.jsonl` by hand.

| Status | Meaning |
|---|---|
| `candidate` | Seen at least twice in one run's own reviews. Not used yet. |
| `confirmed` | From feedback the user approved, seen again in another run, or confirmed by the user. Used. |
| `ineffective` | Applied, and the defect still came back twice. No longer used. |
| `promoted` | Now a rule or a gate in the skill, so it is no longer repeated here. |

```bash
python3 forge/lessons.py collect --spec object-sculpt-spec.json --dry-run
python3 forge/lessons.py collect --spec object-sculpt-spec.json
python3 forge/stage1_intake/search_specs.py "<object type> <part>" --collection lessons --limit 5
python3 forge/lessons.py set-status <id> confirmed|candidate|ineffective|promoted
python3 forge/lessons.py propose
```

`propose` prints a report on lessons confirmed in at least three runs. It never edits the skill: a person decides on
each change. A proposal may add a rule or a gate; it may not lower a gate's threshold.

A lesson holds no project name, image, or file path. `collect` leaves out any text that contains one and says so.
