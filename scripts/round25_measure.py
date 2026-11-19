"""Vector development measurement and one frozen confirmation run."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from scripts.round14_common import write
from scripts.round17_development import ROOT, run
from scripts.round17b_measure import holdout
from scripts.round24_measure import development as previous_development

OUT = Path("var/qa/round25")


def development():
    yield from previous_development()
    for index in range(11, 17):
        folder = f"ms3-holdout{index}"
        for ref in sorted((ROOT / (folder + "-ref")).glob("*.reference.json")):
            key = ref.name.removesuffix(".reference.json")
            if key == "shutdown3":
                continue
            yield key, ROOT / folder / (key + ".pdf"), ref


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=["dev", "holdout"])
    parser.add_argument("--commit")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.set == "holdout":
        holdout(args.commit, OUT, "ms3-holdout17")
    else:
        rows = list(development())
        assert len(rows) == len({key for key, _, _ in rows}) == 53
        with ProcessPoolExecutor(3) as pool:
            write(OUT / "dev.json", dict(pool.map(partial(run, out=OUT), rows)))
