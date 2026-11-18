"""ROUND-18 development sets and single-use, independently prepared holdout."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from scripts.round17b_measure import holdout, third_set
from scripts.round17_development import ROOT, run, songs
from scripts.round17_legacy import edition, editions
from scripts.round14_common import write


OUT = Path("var/qa/round18")


def development():
    yield from songs()
    yield from third_set()
    for ref in sorted((ROOT / "ms3-holdout4-ref").glob("*.reference.json")):
        key = ref.name.removesuffix(".reference.json")
        yield key, ROOT / "ms3-holdout4" / (key + ".pdf"), ref


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=["dev", "legacy", "holdout"])
    parser.add_argument("--commit")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.set == "holdout":
        holdout(args.commit, OUT, "ms3-holdout5")
    else:
        with ProcessPoolExecutor(3) as pool:
            if args.set == "dev":
                results = dict(pool.map(partial(run, out=OUT), development()))
                assert len(results) == 18
            else:
                results = [r for r in pool.map(partial(edition, out=OUT), editions()) if r]
                assert len(results) == 18
            write(OUT / (args.set + ".json"), results)
