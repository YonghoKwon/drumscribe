"""Inspect embedded font licences and fetch upstream OFL font sources."""
from io import BytesIO
from urllib.request import urlopen, Request
import json
from pypdf import PdfReader
from fontTools.ttLib import TTFont
from scripts.round11_probe import BASE, OUT

def fetch(url):
    return urlopen(Request(url, headers={'User-Agent':'drumscribe-outline'}), timeout=60).read()

def embedded(path):
    result = {}
    for page in PdfReader(path).pages:
        for key, obj in page['/Resources'].get('/Font', {}).items():
            font = obj.get_object()
            name = str(font['/BaseFont']).lstrip('/')
            sub = font['/DescendantFonts'][0].get_object() if '/DescendantFonts' in font else font
            desc = sub.get('/FontDescriptor', {}).get_object()
            for kind in ('/FontFile2','/FontFile3'):
                if kind in desc:
                    result[name] = TTFont(BytesIO(desc[kind].get_data()))
    return result

if __name__ == '__main__':
    for name, font in embedded(next(BASE.glob('*Shut_down_Lv1.pdf'))).items():
        print(name, {i:font['name'].getDebugName(i) for i in (1,13,14)})
    tree = json.loads(fetch('https://api.github.com/repos/musescore/MuseScore/git/trees/v3.6.2?recursive=1'))
    print([x['path'] for x in tree['tree'] if x['path'].startswith('fonts/mscore/')])
