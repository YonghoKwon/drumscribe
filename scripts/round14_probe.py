"""Leland glyph/geometry inventory and original M1, without PREP access."""
from collections import Counter
import pdfplumber
import pypdfium2 as pdfium
from backend.app.scores.importer import read_pdf, _staffs, _glyphs
from scripts.round14_common import OUT, SOURCE, FILES, write, sha, summary


def main():
    rows=[]
    for key, name in FILES.items():
        path=SOURCE/name; source_sha=sha(path)
        score=read_pdf(path); write(OUT/'before'/f'{key}.score.json',score)
        inventory=[]
        with pdfplumber.open(path) as pdf:
            metadata=pdf.metadata
            for page in pdf.pages:
                glyphs=_glyphs(page)
                inventory.append(dict(page=page.page_number,staffs=_staffs(page),glyphs=glyphs,
                    lines=page.lines,curves=page.curves,rects=page.rects,
                    text=[c for c in page.chars if not any(0xE000<=ord(t)<=0xF8FF for t in c['text'])],
                    codes=dict(Counter(hex(g['code']) for g in glyphs))))
        write(OUT/'inventory'/f'{key}.json',dict(metadata=metadata,pages=inventory))
        with pdfium.PdfDocument(path) as pdf:
            for i in range(len(pdf)):
                dest=OUT/'pages'/f'{key}-{i+1}.png';dest.parent.mkdir(parents=True,exist_ok=True)
                pdf[i].render(scale=2).to_pil().save(dest)
        assert sha(path)==source_sha
        row=dict(key=key,file=name,source_sha256=source_sha,creator=score['creator'],fonts=score['fonts'],**summary(score))
        rows.append(row);write(OUT/'before/m1.json',rows);print(row,flush=True)


if __name__=='__main__':main()
