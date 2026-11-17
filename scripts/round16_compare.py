"""Compare printed measures by ordinal and unfolded visits by ordinal plus content."""
from collections import Counter
from itertools import zip_longest
from pathlib import Path

from scripts.round14_common import FILES, SOURCE, load, write
from scripts.round15_measure import actual, expected, NAMES, SHAPES, TYPES

OUT = Path("var/qa/round16")
ROOT = SOURCE.parent
NAMES.update({"페달 하이햇": "pedal_hat", "림 클릭": "side_stick", "크로스스틱": "side_stick",
              "림샷": "snare", "라이드 벨": "ride_bell", "스플래시": "splash",
              "차이나": "china", "미들 탐": "mid_tom"})
NAMES.update({name: name for name in NAMES.values()})
SHAPES.update({"0xe0cf": "slashed_filled_oval", "0xe0a2": "open_oval", "0xe0a3": "open_oval", "0xe0b3": "circle-x",
               "0xe0be": "triangle", "0xe0bf": "triangle"})
TYPES["1/16"] = "sixty-fourth"


def evaluate(score, ref):
    measures = ref["measures"]
    index = {m["source_bar"]: i for i, m in enumerate(measures)}
    unique = {b["source_measure"]: b for b in score["bars"]}
    written = []
    causes = Counter()
    for ordinal, (bar, target) in enumerate(zip_longest(
            (unique.get(i) for i in range(1, score["written_measure_count"] + 1)), measures)):
        if bar is None or target is None:
            state = "structure"
        else:
            try:
                got, want = actual(bar), expected(target)
                if bar["time_signature"] != target["meter"]:
                    state = "meter"
                elif got == want:
                    state = "exact"
                else:
                    def project(counter, columns):
                        sums = Counter()
                        for head, count in counter.items():
                            sums[tuple(head[i] for i in columns)] += count
                        return sums
                    state = "articulation"
                    for tag, fields in [("heads", (0, 1)), ("voice/timing", (0, 1, 2, 3, 4, 5)),
                                        ("instrument", (0, 1, 2, 3, 4, 5, 8))]:
                        if project(got, fields) != project(want, fields):
                            state = tag
                            break
            except (StopIteration, KeyError, ValueError, TypeError) as exc:
                state = "incomparable"
                causes[repr(exc)] += 1
        written.append(state)
    visits = []
    wrong_auto = []
    unknown_auto = []
    meters = True
    tempi = True
    tempo = ref["bpm"]
    expected_bpm = {}
    changes = {x["bar"]: x["bpm"] for x in ref.get("tempo_changes", [])}
    for m in measures:
        tempo = changes.get(m["source_bar"], tempo)
        expected_bpm[m["source_bar"]] = tempo
    for i, (bar, n) in enumerate(zip_longest(score["bars"], ref["play_order"])):
        state = "structure"
        if bar is not None and n is not None and bar["source_measure"] - 1 == index[n]:
            state = written[index[n]]
        visits.append(state)
        if bar is None or n is None:
            meters = tempi = False
        else:
            meters &= bar["time_signature"] == measures[index[n]]["meter"]
            tempi &= bar.get("bpm", score["bpm"]) == expected_bpm[n]
        if bar and not bar["review"] and state != "exact":
            (unknown_auto if state == "incomparable" else wrong_auto).append(i + 1)
    return dict(written=dict(Counter(written)), visits=dict(Counter(visits)), reasons=dict(causes),
                wrong_auto=wrong_auto, unknown_auto=unknown_auto, written_states=written,
                p1=dict(length=[len(score["bars"]), len(ref["play_order"])], meters=meters, tempi=tempi,
                        initial=[score["bpm"], ref["bpm"]]))


def development():
    for key in FILES:
        yield key, SOURCE / FILES[key], ROOT / "talkfile-ref-v2" / (key+".reference.json")
    for key in ("love", "peachy", "dalchum"):
        yield key, ROOT / "ms4-holdout" / (key+".pdf"), ROOT / "ms4-holdout-ref" / (key+".reference.json")


if __name__ == "__main__":
    old = Path("var/qa/round15b")
    results = {}
    for key, _, reference in development():
        name = key if key in FILES else key+"-holdout-score"
        results[key] = evaluate(load(old / (name+".json")), load(reference))
    write(OUT / "baseline.json", results)
