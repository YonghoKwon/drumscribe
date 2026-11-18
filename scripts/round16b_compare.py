"""Compare printed heads in quarter-note units, then score each unfolded visit."""
from collections import Counter
from fractions import Fraction
from itertools import zip_longest
import re

from scripts.round16_compare import NAMES, SHAPES, TYPES


def fraction(value):
    if isinstance(value, float):
        raise ValueError("a rational string or integer is required")
    return Fraction(value)


def marks(values):
    result = []
    for value in values:
        tremolo = re.fullmatch(r"tremolo(?:-| \()(\d+)(?: strokes?\))?", value)
        result.append("tremolo-" + tremolo[1] if tremolo else ">" if value == "accent" else value)
    return tuple(sorted(result))


def written_value(name):
    triplet = re.fullmatch(r"(\w+) \(3:2\)", name)
    if triplet:
        return "triplet " + triplet[1]
    return name.removeprefix("grace ")


def wanted_heads(bar):
    grace_targets = {(p["staff_step"], p["voice"], fraction(p["nominal"]))
                     for h in bar["heads"] if (p := h["grace_to"])
                     and ("slashed grace" in h["marks"] or h.get("grace") == "slashed")}
    for h in bar["heads"]:
        parent = h["grace_to"]
        grace = (parent["staff_step"], fraction(parent["nominal"])) if parent else None
        instruments = tuple(sorted(NAMES[name] for name in
                            h["conventional"].removesuffix(" 꾸밈음").split(" 또는 ")))
        labels = list(h["marks"])
        if not parent and (h["staff_step"], h["voice"], fraction(h["nominal"])) in grace_targets:
            labels = [label for label in labels if label != "slashed grace"]
        if h.get("grace") == "slashed" and "slashed grace" not in labels:
            labels.append("slashed grace")
        yield (h["staff_step"], fraction(h["nominal"]), grace, h["parenthesized"], instruments,
               h["head_shape"].replace("circle-x", "circled_x"), h["voice"], fraction(h["written_beats"]),
               written_value(h["written_value"] + " (" + h["tuplet"] + ")"
                             if h.get("tuplet") in ("3:2","6:4") and "(" not in h["written_value"]
                             and not h["written_value"].startswith("triplet ") else h["written_value"]), h["tie"], marks(labels), parent["voice"] if parent else None)


def read_heads(bar):
    rows = {(r["voice"], r["x"]): r for r in bar["rhythm"] if not r.get("implicit")}
    for h in [*bar["hits"], *bar.get("tie_continuations", [])]:
        row = rows[h["voice"], h["group_x"]]
        pos = fraction(h["nominal_start"])
        step = 8 - h["source_step"]
        voice = {1: "up", 2: "down"}[h["voice"]]
        instrument = (h["instrument"],)
        kind = "dotted " * row["dots"] + TYPES[row["base_duration"]]
        count = row["tuplet_count"]
        if count:
            kind = ("triplet " + kind if count == 3 else
                    f"{'16th' if kind == 'sixteenth' else kind} ({count}:4)")
        tie = "continue" if h.get("tie_start") else "stop"
        if h.get("new_attack") is not False:
            tie = "start" if h.get("tie_start") else None
        labels = list(h.get("hat_marks", []))
        if h.get("accent"):
            labels.append(">")
        if h.get("tremolo_slashes"):
            labels.append(f"tremolo-{h['tremolo_slashes']}")
        if h.get("sticking"):
            labels.append(h["sticking"])
        yield (step, pos, None, bool(h.get("ghost")), instrument,
               SHAPES[h["source_head"]].replace("circle-x", "circled_x"), voice,
               fraction(h["duration_quarters"]), kind, tie, marks(labels), None)
        for g in h.get("graces", []):
            duration = g.get("duration_quarters", "1/2")
            yield (8-g["source_step"], pos, (step, pos), False, instrument,
                   SHAPES[g["source_head"]].replace("circle-x", "circled_x"), voice,
                   fraction(duration), TYPES[duration], None,
                   ("slashed grace",) if g.get("slashed") else (), voice)


def compatible(read, wanted, size):
    # Remove exact single-instrument obligations first. Match remaining
    # alternative-instrument heads one-to-one, including duplicate heads.
    remaining = Counter(h[:size] for h in read)
    choices = []
    for head in wanted:
        key = head[:size]
        if len(key[4]) == 1:
            remaining[key] -= 1
        else:
            choices.append([(*key[:4], (name,), *key[5:]) for name in key[4]])
    if any(n < 0 for n in remaining.values()):
        return False
    def assign(i):
        if i == len(choices):
            return not any(remaining.values())
        for key in choices[i]:
            if remaining[key] > 0:
                remaining[key] -= 1
                if assign(i+1):
                    return True
                remaining[key] += 1
        return False
    return assign(0)


def compare_bar(bar, target):
    if bar is None or target is None:
        return "structure", "structure"
    if bar["time_signature"] != target["meter"]:
        return "meter", "meter"
    try:
        read, wanted = list(read_heads(bar)), list(wanted_heads(target))
    except (KeyError, ValueError, TypeError) as exc:
        return "unknown " + str(exc), "unknown " + str(exc)
    performance = "exact"
    for size, cause in [(2, "position/onset"), (4, "grace/parentheses"), (5, "instrument"),
                        (6, "head"), (9, "voice/value"), (12, "tie/marks")]:
        if Counter(h[:size] for h in read) != Counter(h[:size] for h in wanted):
            if size >= 5 and any(len(h[4]) > 1 for h in wanted) and compatible(read, wanted, size):
                performance = "ambiguous instrument"
                continue
            if size <= 5:
                performance = cause
            return performance, cause
    return performance, performance


def evaluate(score, ref):
    measures = ref["measures"]
    index = {m["source_bar"]: i for i, m in enumerate(measures)}
    unique = {b["source_measure"]: b for b in score["bars"]}
    states = [compare_bar(unique.get(i+1), measures[i] if i < len(measures) else None)
              for i in range(max(score["written_measure_count"], len(measures)))]
    tempo = ref["bpm"]
    changes = {c["bar"]: c["bpm"] for c in ref.get("tempo_changes", [])}
    tempi = {}
    for m in measures:
        tempo = changes.get(m["source_bar"], tempo)
        tempi[m["source_bar"]] = tempo
    p1 = score["bpm"] == ref["bpm"]
    visits, wrong, unknown = [], [], []
    for i, (b, n) in enumerate(zip_longest(score["bars"], ref["play_order"]), 1):
        state = ("structure", "structure")
        if b and n in index and b["source_measure"] == index[n]+1:
            state = compare_bar(b, measures[index[n]])
            p1 &= b["time_signature"] == measures[index[n]]["meter"] and b.get("bpm", score["bpm"]) == tempi[n]
        else:
            p1 = False
        visits.append(state)
        if b and not b["review"] and state[1] != "exact":
            (unknown if state[1].startswith(("unknown", "ambiguous")) else wrong).append(i)
    return dict(p1=p1, performance=sum(a=="exact" for a,b in visits), notation=sum(b=="exact" for a,b in visits),
                total=len(visits), written_states=states, wrong_auto=wrong, unknown_auto=unknown,
                normal=sum(b=="exact" for a,b in states),
                flagged=sum(b=="exact" and bool(unique[i]["review"]) for i,(a,b) in enumerate(states,1)))

