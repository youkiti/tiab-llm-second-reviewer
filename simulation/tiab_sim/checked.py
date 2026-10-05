"""Replay human-check audit from LabelView reveals (PROTOCOL.md 14.1).

Only event-log arms are recorded. Human-error and calibrated arms bypass
LabelView and are omitted, rather than reporting their decisions as checks.
"""

import gzip
import json
from pathlib import Path

from .arms import ARMS


def unit(row):
    return row["config"], row["scenario_id"], int(row["rep"]), row["arm"]


def read_checked(directory, runs):
    """Read committed units only; a later retry replaces an orphaned line.

    A checked line is closed before its CSV row is flushed. An interruption
    between those writes leaves an orphan, which is ignored until retried.
    Missing committed lines or damaged files fail rather than undercounting.
    """
    path = Path(directory) / "checked.jsonl.gz"
    if not path.exists():
        raise ValueError("no checked-file: replay must start with --save-checked")
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        entries = {unit(row): row for line in handle if (row := json.loads(line))}
    expected = {unit(row): row for row in runs if row["arm"] in ARMS}
    if expected.keys() - entries.keys():
        raise ValueError("checked-file is missing completed runs; cannot enable --save-checked on resume")
    selected = []
    for key, run in expected.items():
        row = entries[key]
        if row["procedure"] != run["procedure"]:
            raise ValueError("checked-file procedure differs from runs.csv")
        if len(set(row["checked"])) != len(row["checked"]):
            raise ValueError("checked-file contains duplicate ids")
        if "unique_human" in run and len(row["checked"]) != int(run["unique_human"]):
            raise ValueError("checked-file count differs from runs.csv")
        selected.append(row)
    return selected


class CheckedStore:
    """Record without RNG calls. Recording mode must remain fixed on resume."""

    def __init__(self, directory, ids, seen):
        self.path = directory / "checked.jsonl.gz"
        inventory = directory / "checked_reviews.json"
        self.ids = ids
        if ids is None:
            if inventory.exists() or self.path.exists():
                raise ValueError("resume requires --save-checked for this run")
            return
        mapping = {sid: list(values) for sid, values in ids.items()}
        if inventory.exists():
            if json.loads(inventory.read_text(encoding="utf-8")) != mapping:
                raise ValueError("checked review ids differ on resume")
        elif seen:
            raise ValueError("cannot enable --save-checked on resume; start a new output directory")
        else:
            inventory.write_text(json.dumps(mapping) + "\n", encoding="utf-8")
        if self.path.exists():
            with gzip.open(self.path, "rt", encoding="utf-8") as handle:
                recorded = {unit(json.loads(line)) for line in handle}
            if {key for key in seen if key[3] in ARMS} - recorded:
                raise ValueError("checked-file is missing completed runs")
        elif seen:
            raise ValueError("checked-file is missing on resume")
        else:
            self.path.write_bytes(gzip.compress(b""))

    def append(self, config, row, positions):
        record = dict(config=config, scenario_id=row["scenario_id"], rep=row["rep"],
                      arm=row["arm"], procedure=row["procedure"],
                      checked=[self.ids[row["scenario_id"]][int(i)] for i in positions])
        # A complete gzip member per unit is readable after each CSV commit.
        with self.path.open("ab") as handle:
            handle.write(gzip.compress((json.dumps(record) + "\n").encode("utf-8")))


def checked_rows(directory, runs, ids):
    """Count listed record occurrences across reps, with distinct review counts.

    The aggregate hybrid row includes all paths; additional rows partition it
    by procedure. Across repetitions a record is counted once per completed
    run, while review counts use distinct scenario ids. Unsupported arms are
    omitted. 'not in this run' counts unique listed ids absent from all reviews
    with a completed CSV unit, independently of repetition count.
    """
    if not isinstance(ids, list) or any(not isinstance(value, str) for value in ids):
        raise ValueError("ids must be a JSON array of record ids")
    wanted = set(ids)
    entries = read_checked(directory, runs)
    inventory = json.loads((Path(directory) / "checked_reviews.json").read_text(encoding="utf-8"))
    active = {row["scenario_id"] for row in runs}
    present = set().union(*(set(inventory[sid]) for sid in active))
    groups = {}
    for row in entries:
        sid = row["scenario_id"]
        available, checked = set(inventory[sid]), set(row["checked"])
        if not checked <= available:
            raise ValueError("checked-file contains ids outside its review")
        found = wanted & available
        unchecked = found - checked
        keys = [(row["config"], row["arm"], "all")]
        if row["arm"] == "hybrid_fixed":
            keys.append((row["config"], row["arm"], row["procedure"]))
        for key in keys:
            counts = groups.setdefault(key, dict(found=0, checked=0, unchecked=0,
                                                 reviews=set(), reviews_unchecked=set()))
            counts["found"] += len(found)
            counts["checked"] += len(found & checked)
            counts["unchecked"] += len(unchecked)
            if found:
                counts["reviews"].add(sid)
            if unchecked:
                counts["reviews_unchecked"].add(sid)
    result = []
    for (config, arm, procedure), counts in sorted(groups.items()):
        assert counts["checked"] + counts["unchecked"] == counts["found"]
        result.append(dict(config=config, arm=arm, procedure=procedure,
                           **{key: len(value) if isinstance(value, set) else value
                              for key, value in counts.items()}))
    return result, sorted(wanted - present)
