"""The fixed defect vocabulary shared by reviews, user feedback and lessons, so repeats can be counted."""
from __future__ import annotations

TAGS = ("proportion", "silhouette", "missing-part", "attachment", "mirror", "intersection", "material",
        "scale-axis", "export", "other")
# A wish about this one model, such as another colour: worth doing, but not a defect to learn from.
PREFERENCE = "preference"


def parse_defect(value: str) -> dict[str, str]:
    fields = [field.strip() for field in value.split("|")]
    if len(fields) != 3 or not all(fields) or fields[0] not in TAGS:
        raise ValueError(f"--defect reads TAG|PART|FIX with TAG one of {', '.join(TAGS)}; got {value!r}")
    return dict(zip(("tag", "part", "fix"), fields))
