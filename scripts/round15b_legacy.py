"""Read-only MS3 regression and exact-bar comparisons on the reference attack grid."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

from backend.app.scores.importer import read_pdf
from scripts.round14_common import SOURCE, digest, load, sha, write

OUT = Path("var/qa/round15b")
BASELINE = Path("C:/Project/drumscribe-ms4")


def attack_grid(hits, generic_hat):
    grid = Counter()
    for h in hits:
        if h.get("grace") or h.get("new_attack") is False:
            continue
        name = h["instrument"]
        if generic_hat and name in ("closed_hat", "open_hat"):
            name = "hat"
        beat = h.get("beat_fraction")
        tick = Fraction(beat) * 4 if beat is not None else Fraction(str(h["tick"]))
        grid[name, tick.limit_denominator(960)] += 1
    return grid


def check(row):
    path = BASELINE / row["source"]
    score = read_pdf(path)
    key = row["key"]
    same = (sha(path) == row.get("source_sha256"), digest(score) == row.get("score_sha256"))
    result = dict(key=key, hashes=same if "score_sha256" in row else None)
    if key.endswith("-outline"):
        return result
    song, level, _ = key.split("-")
    refs = SOURCE.parent / song
    stem = level if song == "neoreul" else "lv" + level
    reference = refs / (stem + ".reference.v2.json")
    if not reference.exists():
        reference = refs / (stem + ".reference.json")
    if not reference.exists():
        return result
    ref = load(reference)
    differences = []
    for bar in ref["bars"]:
        index = bar["number"] - 1
        expected = attack_grid(bar["hits"] + bar.get("excluded_hits", []), song == "shutdown")
        imported = score["bars"][index] if index < len(score["bars"]) else None
        got = attack_grid(imported["hits"], song == "shutdown") if imported else Counter()
        if (not imported or imported["time_signature"] != bar.get("time_signature", ref["time_signature"])
                or got != expected):
            differences.append(dict(measure=index+1, missing=str(expected-got), extra=str(got-expected)))
    result.update(exact=len(ref["bars"])-len(differences), total=len(ref["bars"]), differences=differences)
    return result


if __name__ == "__main__":
    rows = load(BASELINE / "var/qa/round14/regression-after.json")
    for source in load(SOURCE.parent / "neoreul/sources.json"):
        rows.append(dict(key=f"neoreul-{source['version']}-text", source=source["path"]))
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, rows))
    write(OUT / "legacy.json", results)
