"""Final measurement only: frozen engine + current same-audio inference cache."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.round07_pdf_eval import DEVELOPMENT,write
from scripts.round07_live_prepare import real,OUT

primary=[];mix=[]
for pair in DEVELOPMENT:
    primary.append(real(*pair,current_precise=True));write(OUT/'final-development.json',primary)
    mix.append(real(*pair,mix=True));write(OUT/'final-mix.json',mix)
