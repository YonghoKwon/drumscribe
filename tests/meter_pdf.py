"""Self-authored drum PDFs whose meter changes in the middle.

Extends scripts/round07_fixture.py without changing its output: the same page
geometry, more systems, and the SMuFL time digits. Glyph shapes come from the
OFL outlines already stored with the reader.
"""
import json
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject as A, DecodedStreamObject, DictionaryObject as D, FloatObject,
                           NameObject as N, NumberObject as I)
from scripts.round07_fixture import vector_pdf
from scripts.round11_convert import commands, transform

DIGITS = {'2': 0xE082, '3': 0xE083, '4': 0xE084, '6': 0xE086, '8': 0xE088}
CODES = {'head': 0xE0A4, 'cross': 0xE0A9, 'clef': 0xE069, 'note': 0xECA5, **DIGITS}
OUTLINES = Path(__file__).resolve().parents[1] / 'backend/app/scores/data/outline-glyphs.json'


def _font(writer):
    shapes = {row['code']: row['path'] for row in json.loads(OUTLINES.read_text(encoding='utf-8'))['glyphs']
              if row['family'] == 'Bravura'}

    def stream(data):
        value = DecodedStreamObject()
        value.set_data(data.encode('ascii'))
        return writer._add_object(value)

    procedures, names, mapping = D({}), A([I(1)]), []
    for index, code in enumerate(CODES.values(), 1):
        if code in shapes:
            drawing = commands(transform(shapes[code], (1000, 0, 0, 1000, 0, 0)), 0) + ' f'
        else:
            drawing = '0 -100 400 200 re f 30 w 400 0 m 400 600 l S'
        procedures[N(f'/g{index}')] = stream('295 0 d0 ' + drawing)
        names.append(N(f'/g{index}'))
        mapping.append(f'<{index:02x}> <{code:04x}>')
    cmap = ('/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Own def /CMapType 2 def '
            f'1 begincodespacerange <00> <FF> endcodespacerange {len(mapping)} beginbfchar ' + ' '.join(mapping) +
            ' endbfchar endcmap CMapName currentdict /CMap defineresource pop end end')
    return writer._add_object(D({
        N('/Type'): N('/Font'), N('/Subtype'): N('/Type3'), N('/Name'): N('/SelfMadeMusic'),
        N('/FontBBox'): A([I(0), I(-500), I(1500), I(1500)]),
        N('/FontMatrix'): A([FloatObject(.001), I(0), I(0), FloatObject(.001), I(0), I(0)]),
        N('/FirstChar'): I(1), N('/LastChar'): I(len(CODES)), N('/Widths'): A([I(295)] * len(CODES)),
        N('/Encoding'): D({N('/Type'): N('/Encoding'), N('/Differences'): names}),
        N('/CharProcs'): procedures, N('/Resources'): D({}), N('/ToUnicode'): stream(cmap)}))


def meter_pdf(path, meters, *, printed=None, creator='MuseScore Version: 4.6.0'):
    """Write one eighth-note groove per bar.

    `meters` is what is played. `printed` is the time signature written on the
    page (default: the same); a different value imitates a misread signature.
    """
    printed = printed or meters
    path = Path(path)
    vector_pdf(path)
    source = PdfReader(path).pages[0]
    index = {name: i for i, name in enumerate(CODES, 1)}
    writer, width, height, rows = PdfWriter(), 600, 780, 6
    font = _font(writer)
    text = writer._add_object(D({N('/Type'): N('/Font'), N('/Subtype'): N('/Type1'), N('/BaseFont'): N('/Helvetica')}))
    assert float(source.mediabox.width) == width
    previous = None
    for page_start in range(0, len(meters), rows * 4):
        page = writer.add_blank_page(width=width, height=height)
        out = ['.6 w']

        def glyph(name, x, y, size=20):
            out.append(f'BT /M {size} Tf 1 0 0 1 {x} {y} Tm <{index[name]:02x}> Tj ET')

        if page_start == 0:
            glyph('note', 40, 745, 12)
            out.append('BT /T 12 Tf 50 745 Td (= 120) Tj ET')
        for number in range(page_start, min(page_start + rows * 4, len(meters))):
            row, column = divmod(number - page_start, 4)
            top, x0 = 705 - row * 115, 30 + column * 135
            for line in range(5):
                out.append(f'{x0} {top - line * 5} m {x0 + 135} {top - line * 5} l S')
            out.append(f'{x0 + 135} {top} m {x0 + 135} {top - 20} l S')
            if printed[number] != previous:
                beats, unit = printed[number].split('/')
                glyph(beats, x0 + 3, top - 5)
                glyph(unit, x0 + 3, top - 15)
                previous = printed[number]
            beats, unit = map(int, meters[number].split('/'))
            count, start = beats * 8 // unit, x0 + 25
            for eighth in range(count):
                x = start + eighth * 12
                glyph('cross', x, top + 2.5)
                low = top + 2.5
                if eighth % 4 == 0:
                    low = top - 17.5
                    glyph('head', x, low)
                if eighth % 4 == 2:
                    low = top - 7.5
                    glyph('head', x, low)
                out.append(f'{x + 5.9} {low} m {x + 5.9} {top + 25} l S')
            group = 3 if unit == 8 and beats % 3 == 0 else 4
            for first in range(0, count, group):
                size = min(group, count - first)
                if size > 1:
                    out.append(f'{start + first * 12 + 5.9} {top + 24} {(size - 1) * 12} 2 re f')
        contents = DecodedStreamObject()
        contents.set_data('\n'.join(out).encode('ascii'))
        page[N('/Contents')] = writer._add_object(contents)
        page[N('/Resources')] = D({N('/Font'): D({N('/M'): font, N('/T'): text})})
    writer.add_metadata({'/Creator': creator})
    with path.open('wb') as stream:
        writer.write(stream)
    return path
