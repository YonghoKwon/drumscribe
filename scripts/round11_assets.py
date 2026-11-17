"""Build OFL-only recognition assets from upstream fonts, never user scores."""
from io import BytesIO
from pathlib import Path
import hashlib
from fontTools.ttLib import TTFont
from scripts.round11_fonts import fetch
from scripts.round11_convert import glyph_path
from scripts.round11_probe import write, OUT

SOURCES = [
    ('Bravura', 'https://raw.githubusercontent.com/steinbergmedia/bravura/master/redist/otf/Bravura.otf',
     'https://raw.githubusercontent.com/steinbergmedia/bravura/master/LICENSE.txt'),
    ('BravuraText', 'https://raw.githubusercontent.com/steinbergmedia/bravura/master/redist/otf/BravuraText.otf',
     'https://raw.githubusercontent.com/steinbergmedia/bravura/master/LICENSE.txt'),
    ('Edwin', 'https://raw.githubusercontent.com/MuseScoreFonts/Edwin/main/Edwin-Roman.otf',
     'https://raw.githubusercontent.com/MuseScoreFonts/Edwin/main/LICENSE.txt'),
    *[(f'Tinos-{style}',f'https://raw.githubusercontent.com/googlefonts/tinos/main/fonts/ttf/Tinos-{style}.ttf',
       'https://raw.githubusercontent.com/googlefonts/tinos/main/OFL.txt') for style in ('Regular','Bold','Italic','BoldItalic')],
]

def main():
    from backend.app.scores.importer import KNOWN
    dest=Path('backend/app/scores/data');dest.mkdir(parents=True,exist_ok=True)
    rows=[];sources=[]
    for family,url,lic in SOURCES:
        try:raw=fetch(url);license_text=fetch(lic).decode('utf-8')
        except Exception as exc:raise RuntimeError(f'Required OFL source unavailable: {family}') from exc
        if 'SIL OPEN FONT LICENSE' not in license_text.upper():raise ValueError('OFL required')
        font=TTFont(BytesIO(raw));upem=font['head'].unitsPerEm;cmap=font.getBestCmap()
        (OUT/'fonts').mkdir(parents=True,exist_ok=True);(OUT/'fonts'/f'{family}.otf').write_bytes(raw)
        (dest/f'{family}-OFL.txt').write_text(license_text,encoding='utf-8')
        aliases={0xE0DC:0xE0DB,0xE0E2:0xE0DB}
        codes=KNOWN|set(range(32,127))|set(aliases)
        for code in sorted(codes):
            if code not in cmap:continue
            name=cmap[code];path=glyph_path(font,name)
            if path:rows.append(dict(family=family,code=aliases.get(code,code),source_code=code,path=[(op,*[tuple(v/upem for v in p) for p in pts]) for op,*pts in path],advance=font['hmtx'][name][0]/upem,descent=font['hhea'].descent/upem))
        sources.append(dict(family=family,url=url,license=lic,sha256=hashlib.sha256(raw).hexdigest()))
        print(family,len(rows),flush=True)
    import json
    header=json.dumps(dict(license='OFL-1.1; see adjacent font notices',sources=sources),ensure_ascii=False,indent=2)
    (dest/'outline-glyphs.json').write_text(header[:-2]+',\n  "glyphs": [\n'+',\n'.join(json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in rows)+'\n  ]\n}\n',encoding='utf-8')

if __name__=='__main__':main()
