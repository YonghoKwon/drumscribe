"""Private recovered-page evidence, for geometric diagnosis without references."""
import pdfplumber
from scripts.round11_probe import BASE,write
from scripts.round11b_measure import OUT
from backend.app.scores.outline import recover_page

def main():
    for i,path in enumerate(sorted(BASE.glob('*너를*pdf')),1):
        with pdfplumber.open(path) as doc:
            for pi,p in enumerate(doc.pages,1):
                r=recover_page(p)
                write(OUT/f'debug/file-{i}-page-{pi}.json',{k:getattr(r,k) for k in ('chars','lines','rects','curves','width','height','page_number','outline_unknown','outline_printer')})
                print(i,pi,len(r.chars),flush=True)

if __name__=='__main__':main()
