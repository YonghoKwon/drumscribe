"""Self-authored vector score and Type3 music glyphs; no user-derived fixtures.

The tiny glyph drawings are made here, not extracted from any font or PDF.
They exist to exercise actual PDF extraction/rendering without a font download.
"""
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import (DictionaryObject as D, NameObject as N, NumberObject as I,
                          ArrayObject as A, DecodedStreamObject as Stream)


def vector_pdf(path, measures=4, tie=False):
    writer=PdfWriter();page=writer.add_blank_page(width=600,height=300)
    def obj(value):return writer._add_object(value)
    def stream(data):
        s=Stream();s.set_data(data.encode('ascii'));return obj(s)
    codes={1:0xE0A4,2:0xE0A9,3:0xE4E5,4:0xE4E3,5:0xE084,6:0xE069,7:0xECA5}
    drawings={1:'600 0 d0 0 -100 550 200 re f',2:'600 0 d0 40 w 0 -100 m 550 100 l S 0 100 m 550 -100 l S',
              3:'600 0 d0 40 w 0 200 m 300 0 l 100 -200 l S',4:'600 0 d0 0 0 550 140 re f',
              5:'600 0 d0 40 w 100 300 m 100 0 l 500 0 l S 400 300 m 400 -100 l S',
              6:'600 0 d0 50 w 200 -200 m 200 200 l S 400 -200 m 400 200 l S',
              7:'600 0 d0 0 -100 400 200 re f 30 w 400 0 m 400 600 l S'}
    cmap='/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def /CMapName /Own def /CMapType 2 def 1 begincodespacerange <00> <FF> endcodespacerange '+str(len(codes))+' beginbfchar '+' '.join(f'<{k:02x}> <{v:04x}>' for k,v in codes.items())+' endbfchar endcmap CMapName currentdict /CMap defineresource pop end end'
    names=A([I(1)]+[N('/g'+str(k)) for k in codes])
    font=D({N('/Type'):N('/Font'),N('/Subtype'):N('/Type3'),N('/Name'):N('/SelfMadeMusic'),
            N('/FontBBox'):A([I(0),I(-200),I(600),I(700)]),
            N('/FontMatrix'):A([]),N('/FirstChar'):I(1),N('/LastChar'):I(7),N('/Widths'):A([I(600)]*7),
            N('/Encoding'):D({N('/Type'):N('/Encoding'),N('/Differences'):names}),
            N('/CharProcs'):D({N('/g'+str(k)):stream(v) for k,v in drawings.items()}),N('/Resources'):D({}),N('/ToUnicode'):stream(cmap)})
    from pypdf.generic import FloatObject
    font[N('/FontMatrix')]=A([FloatObject(.001),I(0),I(0),FloatObject(.001),I(0),I(0)])
    textfont=obj(D({N('/Type'):N('/Font'),N('/Subtype'):N('/Type1'),N('/BaseFont'):N('/Helvetica')}))
    page[N('/Resources')]=D({N('/Font'):D({N('/M'):obj(font),N('/T'):textfont})})
    commands=['.6 w','BT /M 12 Tf 40 240 Td <07> Tj ET','BT /T 12 Tf 50 240 Td (= 120) Tj ET']
    def char(code,x,y):commands.append(f'BT /M 20 Tf 1 0 0 1 {x} {y} Tm <{code:02x}> Tj ET')
    for index in range(measures):
        x0=30+index*135;x1=x0+135
        for line in range(5):commands.append(f'{x0} {200-line*5} m {x1} {200-line*5} l S')
        commands.append(f'{x1} 200 m {x1} 180 l S')
        if index==0:char(5,x0+3,195);char(5,x0+3,185)
        start=x0+25
        for tick in range(8):
            x=start+tick*12
            char(2,x,202.5)
            if tick%4==0:char(1,x,182.5)
            if tick%4==2:char(1,x,192.5)
            low=182.5 if tick%4==0 else 192.5 if tick%4==2 else 202.5
            commands.append(f'{x+12} {low} m {x+12} 225 l S')
        for first in (0,4):commands.append(f'{start+first*12+12} 224 36 2 re f')
        if tie and index==0:
            a=start+9;b=start+24
            commands.append(f'{a} 198 m {a+3} 194 {b-3} 194 {b} 198 c {b-3} 196 {a+3} 196 {a} 198 c f')
    page[N('/Contents')]=stream('\n'.join(commands))
    writer.add_metadata({'/Creator':'drumscribe self-authored test score'})
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('wb') as f:writer.write(f)
    return path


def audio_fixture(path,measures=4):
    import numpy as np
    import soundfile as sf
    sr=44100;times=[.5+i*.25 for i in range(measures*8)];rng=np.random.default_rng(707)
    pcm=np.zeros(int((times[-1]+.5)*sr),dtype=np.float32)
    for i,time in enumerate(times):
        t=np.arange(int(.12*sr))/sr;noise=rng.normal(0,.12,len(t));sound=np.concatenate(([0],np.diff(noise)))*np.exp(-t*90)
        if i%4==0:sound+=.8*np.sin(2*np.pi*70*t)*np.exp(-t*50)
        if i%4==2:sound+=(rng.normal(0,.3,len(t))+.3*np.sin(2*np.pi*190*t))*np.exp(-t*60)
        start=int(time*sr);pcm[start:start+len(t)]+=sound
    sf.write(path,pcm,sr,subtype='PCM_16');return times


if __name__=='__main__':
    import sys
    vector_pdf(sys.argv[1])
