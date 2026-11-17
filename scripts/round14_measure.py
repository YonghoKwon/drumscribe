"""M1 and immutable prediction evidence; no reference access."""
import time
from backend.app.scores.importer import read_pdf
from scripts.round14_common import OUT,SOURCE,FILES,write,sha,digest,summary


def main():
    rows=[]
    for key,name in FILES.items():
        path=SOURCE/name;start=time.monotonic();before=sha(path)
        score=read_pdf(path);target=OUT/'final'/f'{key}.score.json';write(target,score)
        assert sha(path)==before
        rows.append(dict(key=key,file=name,source_sha256=before,prediction_sha256=sha(target),
                         score_digest=digest(score),seconds=time.monotonic()-start,**summary(score)))
        write(OUT/'m1.json',rows);print(rows[-1],flush=True)


if __name__=='__main__':main()
