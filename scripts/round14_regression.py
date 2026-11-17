"""Fresh before/after full-JSON hashes for MuseScore 3 and outline paths."""
import argparse
from backend.app.scores.importer import read_pdf
from scripts.round11_probe import BASE, PATTERNS
from scripts.round11_convert import convert
from scripts.round14_common import OUT, write, load, sha, digest


def main():
    p=argparse.ArgumentParser();p.add_argument('--before',action='store_true');a=p.parse_args()
    before={} if a.before else {r['key']:r for r in load(OUT/'regression-before.json')}
    rows=[]
    for song,pattern in PATTERNS.items():
        for level in (1,2,3):
            source=next(BASE.glob(pattern.format(level=level)))
            outline=OUT/'regression'/song/f'lv{level}.pdf'
            if a.before:convert(source,outline)
            for kind,path in (('text',source),('outline',outline)):
                key=f'{song}-{level}-{kind}';source_sha=sha(path)
                score=read_pdf(path);score_hash=digest(score)
                row=dict(key=key,source=str(path),source_sha256=source_sha,score_sha256=score_hash)
                write(OUT/'regression'/song/f'lv{level}.{kind}.{"before" if a.before else "after"}.json',score)
                if not a.before:row['unchanged']=before[key]['score_sha256']==score_hash and before[key]['source_sha256']==source_sha
                assert sha(path)==source_sha
                rows.append(row);write(OUT/f'regression-{"before" if a.before else "after"}.json',rows)
                print(key,score_hash[:12],row.get('unchanged','baseline'),flush=True)


if __name__=='__main__':main()
