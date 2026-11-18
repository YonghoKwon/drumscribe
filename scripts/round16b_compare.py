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
        tremolo = re.fullmatch(r"tremolo(?:[-_]| \()(\d+)(?: strokes?\))?", value)
        aliases={"accent":">","marcato":"^","strong accent":"^","staccato dot":"staccato"}
        result.append("tremolo-" + tremolo[1] if tremolo else aliases.get(value,value))
    return tuple(sorted(result))


def written_value(name):
    name = re.sub(r"^16th\b","sixteenth",name)
    triplet = re.fullmatch(r"([\w -]+) \(3:2\)", name)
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


def read_heads(bar, hand_directions_as_marks=True):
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
                    f"{kind} ({count}:4)")
        tie = "continue" if h.get("tie_start") else "stop"
        if h.get("new_attack") is not False:
            tie = "start" if h.get("tie_start") else None
        labels = [*h.get("hat_marks", []), *h.get("articulations", [])]
        if hand_directions_as_marks:
            labels.extend(d["text"] for d in bar.get("hand_directions", [])
                          if (d["nominal"], d["step"], d["voice"]) ==
                          (h["nominal_start"], h["source_step"], h["voice"]))
        if h.get("small_head"):
            labels.append("small_head")
        if h.get("accent"):
            labels.append(">")
        if h.get("tremolo_slashes"):
            labels.append(f"tremolo-{h['tremolo_slashes']}")
        if h.get("sticking"):
            labels.append(h["sticking"])
        yield (step, pos, None, bool(h.get("ghost")), instrument,
               h.get("head_shape", SHAPES[h["source_head"]]).replace("circle-x", "circled_x"), voice,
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


def compare_rests(bar, target):
    read = []
    for row in bar["rhythm"]:
        if row.get("implicit") or row["heads"]:
            continue
        duration = fraction(row["duration"])
        if bar.get("multi_measure_rest") and not row.get("base_duration"):
            name = "whole"
        else:
            name = "dotted " * row.get("dots",0) + TYPES[row.get("base_duration",row["duration"])]
        count = row.get("tuplet_count")
        if count:
            name = "triplet " + name if count==3 else f"{name} ({count}:4)"
        read.append(({1:"up",2:"down"}[row["voice"]],fraction(row["position"]),duration,name))
    expected = []
    for rest in target["rests"]:
        name = rest["written_value"]
        if name in ("measure rest","whole measure rest"):
            name = "whole"
        if rest.get("tuplet") and "(" not in name and not name.startswith("triplet "):
            name += " (" + rest["tuplet"] + ")"
        expected.append((rest["voice"],fraction(rest["nominal"]),fraction(rest["written_beats"]),written_value(name)))
    return Counter(read)==Counter(expected)


def compare_bar(bar, target):
    if bar is None or target is None:
        return "structure", "structure"
    if bar["time_signature"] != target["meter"]:
        return "meter", "meter"
    try:
        read, wanted = list(read_heads(bar, "hand_directions" not in target)), list(wanted_heads(target))
    except (KeyError, ValueError, TypeError) as exc:
        return "unknown " + str(exc), "unknown " + str(exc)
    def played(heads):
        return Counter((h[0], h[1], h[4]) for h in heads if h[9] not in ("continue","stop"))
    performance = "exact"
    if played(read) != played(wanted):
        performance = ("instrument" if Counter(h[:2] for h in read)==Counter(h[:2] for h in wanted)
                       else "position/onset")
    for size, cause in [(2, "position/onset"), (4, "grace/parentheses"), (5, "instrument"),
                        (6, "head"), (9, "voice/value"), (12, "tie/marks")]:
        if Counter(h[:size] for h in read) != Counter(h[:size] for h in wanted):
            if size >= 5 and any(len(h[4]) > 1 for h in wanted) and compatible(read, wanted, size):
                if performance != "exact":
                    performance = "ambiguous instrument"
                continue
            return performance, cause
    if "hand_directions" in target:
        printed = Counter((d["text"], fraction(d["nominal"]), fraction(d["nominal"]))
                          for d in bar.get("hand_directions", []))
        if printed != Counter(target["hand_directions"]):
            return performance, "hand direction"
    if "rests" in target:
        try:
            if not compare_rests(bar,target):
                return performance, "rest/voice/value"
        except (KeyError,TypeError,ValueError) as error:
            return performance, "unknown rest " + str(error)
    return performance, "ambiguous instrument" if any(len(h[4]) > 1 for h in wanted) else "exact"


def measures_with_hand_directions(ref):
    hands = [d for d in ref.get("directions", []) if isinstance(d, dict)
             and re.fullmatch(r"[LR](?:\s+[LR])*", d.get("text", "").strip())]
    measures = ref["measures"]
    if hands:
        measures = [dict(m, hand_directions=[]) for m in measures]
        by_number = {m["source_bar"]: m for m in measures}
        for d in hands:
            bar, start = d["from"]
            end_bar, end = d["through"]
            letters = d["text"].split()
            target = by_number[bar]
            first, last = fraction(start), fraction(end)
            if len(letters) > 1 and bar == end_bar:
                # Only the independent reference supplies the rhythmic columns.
                positions = sorted({fraction(h["nominal"]) for h in target["heads"]
                                    if not h["grace_to"] and first <= fraction(h["nominal"]) <= last})
                if (len(positions) == len(letters) and positions[0] == first and positions[-1] == last):
                    target["hand_directions"].extend((letter, pos, pos) for letter, pos in zip(letters, positions))
                    continue
            # An unresolved span remains an explicit, unmatched obligation.
            target["hand_directions"].append((d["text"].strip(), first, last if end_bar == bar else (end_bar, last)))
    return measures


def evaluate(score, ref):
    measures = measures_with_hand_directions(ref)
    index = {m["source_bar"]: i for i, m in enumerate(measures)}
    unique = {b["source_measure"]: b for b in score["bars"]}
    states = [compare_bar(unique.get(i+1), measures[i] if i < len(measures) else None)
              for i in range(max(score["written_measure_count"], len(measures)))]
    tempo = ref["bpm"]
    changes = {c["bar"]: c["bpm"] for c in ref.get("tempo_changes", [])}
    tempo_words = {}
    for direction in ref.get("directions", []):
        if isinstance(direction, dict):
            numeric = re.fullmatch(r"\s*♩\s*=\s*(\d+(?:\.\d+)?)\s*", direction.get("text", ""))
            word = re.sub(r"[\s.]+", "", direction.get("text", "").lower())
            if direction.get("from") and word in {"rit", "ritardando", "accel", "accelerando", "점점느리게", "점점빠르게"}:
                tempo_words[direction["from"][0]] = word
            if numeric and direction.get("from"):
                changes.setdefault(direction["from"][0], float(numeric[1]))
    tempi = {}
    for m in measures:
        tempo = changes.get(m["source_bar"], tempo)
        tempi[m["source_bar"]] = tempo
    p1 = (score["bpm"] == ref["bpm"] and score["written_measure_count"]==len(measures)
          and len(score["bars"])==len(ref["play_order"]))
    visits, wrong, unknown = [], [], []
    position_onset = 0
    for i, (b, n) in enumerate(zip_longest(score["bars"], ref["play_order"]), 1):
        state = ("structure", "structure")
        if b and n in index and b["source_measure"] == index[n]+1:
            state = states[index[n]]
            try:
                position_onset += (Counter(h[:2] for h in read_heads(b)) ==
                                   Counter((h["staff_step"], fraction(h["nominal"])) for h in measures[index[n]]["heads"]))
            except (KeyError, TypeError, ValueError):
                pass
            if n in tempo_words:
                word = re.sub(r"[\s.]+", "", b.get("tempo_word", "").lower())
                p1 &= word == tempo_words[n]
            p1 &= b["time_signature"] == measures[index[n]]["meter"] and b.get("bpm", score["bpm"]) == tempi[n]
        else:
            p1 = False
        visits.append(state)
        if b and not b["review"] and state[1] != "exact":
            (unknown if state[1].startswith(("unknown", "ambiguous")) else wrong).append(i)
    return dict(p1=p1, position_onset=position_onset, performance=sum(a=="exact" for a,b in visits), notation=sum(b=="exact" for a,b in visits),
                total=len(visits), written_states=states, wrong_auto=wrong, unknown_auto=unknown,
                normal=sum(b=="exact" for a,b in states),
                flagged=sum(b=="exact" and bool(unique[i]["review"]) for i,(a,b) in enumerate(states,1)))

