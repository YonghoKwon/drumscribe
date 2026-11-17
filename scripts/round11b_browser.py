"""ROUND-11 acceptance with isolated output and ports 8900/8901 only."""
from scripts import round11_browser as browser
from scripts import round11_excerpts as excerpts
from scripts.round11b_measure import OUT


def main():
    browser.OUT=OUT;browser.DEST=OUT/'browser';excerpts.OUT=OUT
    browser.main()


if __name__=='__main__':main()
