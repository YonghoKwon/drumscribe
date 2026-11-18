"""ROUND-24 development sets and single-use, independently prepared holdout."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from scripts.round17b_measure import holdout
from scripts.round17_development import ROOT, run
from scripts.round17_legacy import edition, editions
from scripts.round23_measure import development as previous_development, silent_visits
from scripts.round14_common import load, write


OUT = Path("var/qa/round24")


def development():
    yield from previous_development()
    for ref in sorted((ROOT / "ms3-holdout10-ref").glob("*.reference.json")):
        key = ref.name.removesuffix(".reference.json")
        yield key, ROOT / "ms3-holdout10" / (key + ".pdf"), ref


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=["dev", "legacy", "holdout"])
    parser.add_argument("--commit")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.set == "holdout":
        holdout(args.commit, OUT, "ms3-holdout11")
        results = load(OUT / "holdout-results.json")
        for key, result in results.items():
            if "after" in result:
                score = load(OUT / (key + "-holdout.json"))
                result["silent_visits"] = silent_visits(score, result)
        write(OUT / "holdout-results.json", results)
    else:
        with ProcessPoolExecutor(3) as pool:
            if args.set == "dev":
                results = dict(pool.map(partial(run, out=OUT), development()))
                assert len(results) == 36
            else:
                results = [r for r in pool.map(partial(edition, out=OUT), editions()) if r]
                assert len(results) == 18
            write(OUT / (args.set + ".json"), results)
