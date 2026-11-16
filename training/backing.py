"""Range-read a few non-evaluation STAR songs from its split ZIP, not 181GB."""
import bisect
import io
import struct
import sys
import zlib
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile
from training.prepare import request
from training.common import ROOT, DATA, read, write, order, digest


class Multipart(io.RawIOBase):
    def __init__(self):
        self.urls=[f'https://zenodo.org/records/15690078/files/STAR_Drums_full.zip.part-a{c}?download=1' for c in 'abcdef']
        self.sizes=[]
        for url in self.urls:
            print('STAR HEAD',url.rsplit('/',1)[-1],flush=True)
            with urlopen(Request(url,method='HEAD'),timeout=20) as r:
                self.sizes.append(int(r.headers['Content-Length']))
        self.ends=[]
        for size in self.sizes:self.ends.append((self.ends[-1] if self.ends else 0)+size)
        self.length=self.ends[-1];self.position=0;self.downloaded=0

    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        self.position=(0 if whence==0 else self.position if whence==1 else self.length)+offset
        return self.position
    def read(self,size=-1):
        size=min(self.length-self.position,size if size>=0 else self.length)
        if size>1024*1024:
            from concurrent.futures import ThreadPoolExecutor
            start=self.position
            chunks=[]
            for offset in range(0,size,1024*1024):
                absolute=start+offset;i=bisect.bisect_right(self.ends,absolute)
                local=absolute-(self.ends[i-1] if i else 0)
                count=min(1024*1024,size-offset,self.sizes[i]-local)
                if count!=min(1024*1024,size-offset):raise RuntimeError('Large range crosses multipart boundary; use smaller range')
                chunks.append((self.urls[i],local,count))
            print('STAR ranged read',size,'bytes',len(chunks),'blocks',flush=True)
            with ThreadPoolExecutor(max_workers=6) as pool:
                result=list(pool.map(lambda args:request(*args),chunks))
            self.position+=size;self.downloaded+=size
            return b''.join(result)
        result=[]
        while size>0:
            i=bisect.bisect_right(self.ends,self.position)
            start=self.position-(self.ends[i-1] if i else 0)
            count=min(size,self.sizes[i]-start)
            result.append(request(self.urls[i],start,count));self.downloaded+=count
            self.position+=count;size-=count
        return b''.join(result)


def song_key(name):
    return Path(name).stem.removesuffix('_non_drum').lower()


def main():
    frozen=ROOT/'training/backing.json'
    if frozen.exists():raise RuntimeError('Backing selection already frozen')
    remote=Multipart()
    print('STAR combined bytes',remote.length,flush=True)
    excluded={song_key(n) for n in read(ROOT/'training/manifest.json')['excluded_accompaniment_files']}
    with ZipFile(remote) as archive:
        print('STAR central directory loaded',len(archive.namelist()),flush=True)
        candidates=sorted([n for n in archive.namelist() if '/audio/non_drum/' in n and n.endswith('.flac') and song_key(n) not in excluded and '/training/' in n],key=order)
        selected=[];seen=set(excluded)
        for name in candidates:
            if song_key(name) in seen:continue
            seen.add(song_key(name));selected.append(name)
            if len(selected)==4:break
        if len(selected)!=4:raise RuntimeError('Need 4 independent non-evaluation backing songs')
        rows=[]
        for i,name in enumerate(selected):
            print('Fetching non-evaluation backing',name,flush=True)
            info=archive.getinfo(name)
            remote.seek(info.header_offset);data=remote.read(info.compress_size+65536)
            header=struct.unpack('<4s5H3I2H',data[:30]);offset=30+header[-2]+header[-1]
            payload=zlib.decompress(data[offset:offset+info.compress_size],-15) if info.compress_type==8 else data[offset:offset+info.compress_size]
            if len(payload)!=info.file_size or zlib.crc32(payload)!=info.CRC:raise RuntimeError('STAR member integrity failed')
            path=DATA/'stems/backing'/Path(name).name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(payload)
            rows.append(dict(member=name,path=path.relative_to(ROOT).as_posix(),sha256=digest(path),
                             partition='validation' if i==3 else 'train',song=song_key(name),bytes=len(payload)))
        # Preserve the original per-source licenses without guessing a license.
        licenses=[]
        for name in archive.namelist():
            if '/LICENSE/' in name and not name.endswith('/'):
                path=DATA/'downloads/star-licenses'/Path(name).name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(archive.read(name));licenses.append(str(path.relative_to(ROOT)))
    write(frozen,dict(source='https://zenodo.org/records/15690078',selection='first 4 SHA256-ordered unique official training backing songs excluding every evaluation song; fourth held out',
          excluded_songs=sorted(excluded),song_overlap=0,downloaded_bytes=remote.downloaded,tracks=rows,licenses=licenses))
    print(read(frozen),flush=True)


if __name__=='__main__':main()
