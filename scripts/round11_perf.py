"""Check exact shape-coalescing parity against the pushed implementation."""
import subprocess
import time
import types
import pdfplumber
from backend.app.scores import outline
from pdfminer.pdfinterp import PDFResourceManager,PDFPageInterpreter
from scripts.round11_probe import OUT,write

def main():
    old=types.ModuleType('backend.app.scores.outline_frozen');old.__file__=outline.__file__
    source=subprocess.check_output(['git','show','4de0cb7:backend/app/scores/outline.py']).decode('utf-8')
    exec(compile(source,outline.__file__,'exec'),old.__dict__)
    with pdfplumber.open(OUT/'corpus/shutdown/lv2.pdf') as pdf:
        page=pdf.pages[0];m=PDFResourceManager();d=outline.Paths(m,page.height);PDFPageInterpreter(m,d).process_page(page.page_obj)
        start=time.monotonic();a=old.coalesce_nested(d.shapes,4.2525);old_seconds=time.monotonic()-start
        start=time.monotonic();b=outline.coalesce_nested(d.shapes,4.2525);new_seconds=time.monotonic()-start
        assert a==b
        row=dict(exact_shape_parity=True,shapes=len(a),old_seconds=old_seconds,new_seconds=new_seconds)
        write(OUT/'coalesce-parity.json',row);print(row,flush=True)

if __name__=='__main__':main()
