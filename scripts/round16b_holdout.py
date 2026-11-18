"""One sealed measurement after the implementation commit and PREP marker."""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import traceback

from backend.app.scores.importer import read_pdf
from scripts.round14_common import sha, load, write
from scripts.round16_compare import ROOT
from scripts.round16b_compare import evaluate

OUT = Path("var/qa/round16b")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("commit")
    args = parser.parse_args()
    if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != args.commit:
        parser.error("the frozen commit must be checked out")
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "backend", "frontend", "scripts", "tests"], check=True)
    marker = ROOT / "ms3-holdout2-prep-done.json"
    manifest = load(marker)["sha256"]
    signed = {Path(p).name: digest for p, digest in manifest.items()}
    pairs = []
    for pdf in sorted((ROOT / "ms3-holdout2").glob("*.pdf")):
        ref = ROOT / "ms3-holdout2-ref" / (pdf.stem + ".reference.json")
        for path in (pdf, ref):
            if sha(path) != signed[path.name]:
                raise ValueError(f"PREP digest mismatch for {path.name}")
        pairs.append((pdf, ref))
    if len(pairs) != 3:
        raise ValueError("expected three signed pairs")
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "holdout-start.txt").open("x", encoding="utf8") as receipt:
        receipt.write(f"{datetime.now().astimezone().isoformat()} {args.commit} {sha(marker)}\n")
    results = {}
    for pdf, reference in pairs:
        row = dict(pdf_sha256=signed[pdf.name], reference_sha256=signed[reference.name])
        try:
            score = read_pdf(pdf, retain_notation=True)
            write(OUT / (pdf.stem + "-holdout.json"), score)
            row.update(evaluate(score, load(reference)))
        except Exception:
            row["error"] = traceback.format_exc()
        results[pdf.stem] = row
        write(OUT / "holdout-results.json", results)


if __name__ == "__main__":
    main()

