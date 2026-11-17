"""One CPU import per signed PDF, scored against the frozen ROUND-15 v2 contract."""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import traceback

from backend.app.scores.importer import read_pdf
from scripts.round14_common import SOURCE, load, sha, write
from scripts.round15_measure import actual, expected, NAMES, SHAPES, TYPES

ROOT = SOURCE.parent
OUT = Path("var/qa/round15b")
KEYS = ("love", "peachy", "dalchum")


def evaluate(score, ref):
    measures = {m["source_bar"]: m for m in ref["measures"]}
    order = ref["play_order"]
    unique = {}
    for bar in score["bars"]:
        unique.setdefault(bar["source_measure"], bar)
    wrong_auto = []
    differences = []

    def matches(bar, number):
        wanted = measures.get(number)
        if not bar or not wanted or bar["source_measure"] != number or bar["time_signature"] != wanted["meter"]:
            return False
        try:
            return actual(bar) == expected(wanted)
        except (ValueError, KeyError, TypeError, StopIteration) as exc:
            differences.append(dict(source=number, comparison_error=repr(exc)))
            return False

    written = sum(matches(unique.get(n), n) for n in measures)
    visits = 0
    for i in range(max(len(order), len(score["bars"]))):
        bar = score["bars"][i] if i < len(score["bars"]) else None
        number = order[i] if i < len(order) else None
        if matches(bar, number):
            visits += 1
        else:
            differences.append(dict(visit=i+1, expected_source=number,
                                    imported_source=bar["source_measure"] if bar else None))
            if bar and not bar["review"]:
                wrong_auto.append(i+1)
    p1 = dict(bpm=[score["bpm"], ref["bpm"]], visits=[len(score["bars"]), len(order)],
              meter=[score["time_signature"], ref["measures"][0]["meter"]],
              all_meters=len(order)==len(score["bars"]) and all(
                  b["time_signature"]==measures[n]["meter"] for b,n in zip(score["bars"],order)))
    return dict(written=[written,len(set(measures)|set(unique))], visits=[visits,max(len(order),len(score["bars"]))],
                auto=sum(not b["review"] for b in score["bars"]), wrong_auto=wrong_auto, p1=p1, differences=differences)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--frozen-commit", required=True)
    args=parser.parse_args()
    commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    if commit != subprocess.check_output(["git","rev-parse",args.frozen_commit],text=True).strip():
        parser.error("HEAD differs from frozen implementation")
    for command in (["git","diff","--quiet","HEAD","--","backend","frontend","scripts","tests"],
                    ["git","merge-base","--is-ancestor","f471a5d",commit]):
        subprocess.run(command,check=True)
    if commit.startswith("f471a5d"):
        parser.error("implementation has not been frozen")
    marker=ROOT / "ms4-holdout-prep-done.json"
    if not marker.is_file():
        parser.error("PREP marker missing")
    signed=load(marker)
    OUT.mkdir(parents=True,exist_ok=True)
    receipt=OUT / "holdout-started.txt"
    with receipt.open("x",encoding="utf8") as f:
        f.write(f"{datetime.now().astimezone().isoformat()} {commit} {sha(marker)}")
    result=dict(commit=commit, marker_sha256=sha(marker), songs={})
    NAMES.update({"페달 하이햇":"pedal_hat","림 클릭":"side_stick","크로스스틱":"side_stick","라이드 벨":"ride_bell",
                  "스플래시":"splash","차이나":"china","미들 탐":"mid_tom"})
    SHAPES.update({"0xe0a2":"open_oval","0xe0a3":"open_oval","0xe0b3":"circle-x","0xe0be":"triangle","0xe0bf":"triangle"})
    TYPES["1/16"]="sixty-fourth"
    import json
    manifest=json.dumps(signed).lower()
    for key in KEYS:
        row=result["songs"][key]={}
        try:
            pdf=ROOT / "ms4-holdout" / (key+".pdf")
            reference=ROOT / "ms4-holdout-ref" / (key+".reference.json")
            row["reference_sha256"]=sha(reference)
            if row["reference_sha256"] not in manifest:
                raise ValueError("reference digest absent from PREP marker")
            ref=load(reference)
            row["pdf_sha256"]=sha(pdf)
            if row["pdf_sha256"] != ref["source_pdf"]["sha256"].lower():
                raise ValueError("PDF differs from signed reference")
            score=read_pdf(pdf)
            write(OUT / (key+"-holdout-score.json"),score)
            row.update(evaluate(score,ref))
        except Exception:
            row["error"]=traceback.format_exc()
        write(OUT / "holdout-result.json",result)
        print(key,{k:v for k,v in row.items() if k not in ("differences",)},flush=True)


if __name__=="__main__":
    main()
