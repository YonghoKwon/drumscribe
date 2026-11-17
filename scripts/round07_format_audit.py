"""Format audit for PDFs rejected by glyph extraction; no OCR or source writes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.round07_pdf_eval import BASE,OUT,write
import pdfplumber

rows=[]
for path in BASE.glob('윤도현*.pdf'):
    with pdfplumber.open(path) as pdf:
        rows.append(dict(pdf=path.name,pages=len(pdf.pages),creator=pdf.metadata.get('Creator'),producer=pdf.metadata.get('Producer'),
                         page_objects=[dict(page=p.page_number,chars=len(p.chars),lines=len(p.lines),rects=len(p.rects),curves=len(p.curves),images=len(p.images),fonts=sorted({c['fontname'] for c in p.chars})) for p in pdf.pages]))
write(OUT/'format-audit.json',rows)
print(rows)
