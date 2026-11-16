"""Freeze metadata-only splits, then range-fetch ONLY those members. No predictions."""
import argparse
import csv
import io
import json
import struct
import sys
import time
import zlib
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile
from training.common import ROOT, DATA, CONFIG, read, write, digest, order

EGMD_URL = 'https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip'


def freeze():
    dest = ROOT/'training/manifest.json'
    if dest.exists():
        raise RuntimeError('Manifest already frozen; refusing reselection')
    cfg = read(CONFIG)
    excluded, backing = set(), set()
    paths = sorted((ROOT/'evaluation/datasets').glob('*.json'))
    for path in paths:
        for track in read(path).get('tracks', []):
            if track.get('performance'):
                excluded.add(track['performance'])
            if track.get('accompaniment_member'):
                backing.add(Path(track['accompaniment_member']).name)
    meta = ROOT/'evaluation/datasets/egmd/downloads/e-gmd-v1.0.0.csv'
    rows = list(csv.DictReader(meta.open(encoding='utf-8')))
    eligible = [r for r in rows if r['split']=='train' and r['id'] not in excluded]
    chosen = []
    for split, hours in [('train', cfg['target_train_hours']), ('validation',cfg['target_validation_hours'])]:
        candidates = [r for r in eligible if (r['drummer']==cfg['validation_drummer']) == (split=='validation')]
        # Limit fragmented, extremely short fills to 10% of the source hours.
        # Both pools are hash ordered and fixed without model output.
        candidates.sort(key=lambda r: order(r['audio_filename']))
        elapsed = short = 0.
        for row in candidates:
            seconds = float(row['duration'])
            if seconds < 20 and short >= hours*360:
                continue
            chosen.append(dict(partition=split, performance=row['id'], drummer=row['drummer'],
                               session=row['session'], kit=row['kit_name'], official_split=row['split'],
                               audio_member=row['audio_filename'], midi_member=row['midi_filename'],
                               audio='evaluation/datasets/finetune/audio/'+row['audio_filename'],
                               midi='evaluation/datasets/finetune/midi/'+row['midi_filename'], duration=seconds))
            elapsed += seconds
            if seconds < 20: short += seconds
            if elapsed >= hours*3600: break
    groups = {s:{r['performance'] for r in chosen if r['partition']==s} for s in ('train','validation')}
    sessions = {s:{r['session'] for r in chosen if r['partition']==s} for s in groups}
    assert not (groups['train'] & groups['validation'] or (groups['train']|groups['validation']) & excluded)
    assert not sessions['train'] & sessions['validation']
    report = dict(excluded_performances=sorted(excluded), excluded_accompaniment_files=sorted(backing),
                  metadata_sha256=digest(meta), frozen_manifests={str(p.relative_to(ROOT)):digest(p) for p in paths},
                  performance_overlap=0, session_overlap=0, drummer_overlap=0,
                  user_material_used=False, official_train_only=True,
                  selection='SHA256(ROUND-04:audio_filename); hold out drummer3; short tracks limited to 10% source hours',
                  hours={s:sum(r['duration'] for r in chosen if r['partition']==s)/3600 for s in groups},
                  counts={s:sum(r['partition']==s for r in chosen) for s in groups}, tracks=chosen)
    write(dest, report)
    print(json.dumps({k:v for k,v in report.items() if k!='tracks'},indent=2),flush=True)


def request(url, start, length):
    for attempt in range(6):
        try:
            with urlopen(Request(url,headers={'Range':f'bytes={start}-{start+length-1}'}),timeout=120) as response:
                if response.status != 206:
                    raise RuntimeError('Range ignored; refusing full download')
                data=response.read()
            if len(data)!=length: raise IOError('Short range read')
            return data
        except Exception:
            if attempt==5: raise
            time.sleep(2**attempt)


def fetch_member(remote, info):
    # One HTTP request per member, including local header and deflate body.
    data = request(remote.url,info.header_offset,min(info.compress_size+65536,remote.length-info.header_offset))
    header = struct.unpack('<4s5H3I2H',data[:30])
    if header[0]!=b'PK\x03\x04': raise ValueError('Bad local ZIP header')
    offset=30+header[-2]+header[-1]
    compressed=data[offset:offset+info.compress_size]
    decoded=zlib.decompress(compressed,-15) if info.compress_type==8 else compressed
    if len(decoded)!=info.file_size or zlib.crc32(decoded)!=info.CRC:
        raise ValueError('ZIP member CRC/length mismatch')
    return decoded, len(data)


def download(limit=None):
    from scripts.remote_zip import RemoteZipFile
    manifest=read(ROOT/'training/manifest.json')
    # Enforce the commit barrier before any training source download.
    import subprocess, shutil
    subprocess.run(['git','ls-files','--error-unmatch','training/manifest.json'],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['git','diff','--quiet','HEAD','--','training/manifest.json','training/round04.json'],check=True)
    if shutil.disk_usage(ROOT).free < 40*1024**3: raise RuntimeError('Need >=40GiB disk free')
    remote=RemoteZipFile(EGMD_URL)
    records=read(DATA/'downloads/integrity.json') if (DATA/'downloads/integrity.json').exists() else {}
    with ZipFile(remote) as archive:
        selected=manifest['tracks']
        if limit:
            # Include BOTH train and validation in the smoke subset.
            selected=[r for s in ('train','validation') for r in [t for t in manifest['tracks'] if t['partition']==s][:limit]]
        total=sum(archive.getinfo('e-gmd-v1.0.0/'+r[k+'_member']).compress_size for r in manifest['tracks'] for k in ('audio','midi'))
        if total>150_000_000_000: raise RuntimeError('Download >150GB: immediate report required before downloading')
        print(f'Planned compressed source bytes={total}',flush=True)
        from concurrent.futures import ThreadPoolExecutor, as_completed
        def fetch_row(row):
            updated={}
            for kind in ('midi','audio'):
                path=ROOT/row[kind]
                key=str(path.relative_to(ROOT))
                if key in records and path.exists() and digest(path)==records[key]['sha256']: continue
                info=archive.getinfo('e-gmd-v1.0.0/'+row[kind+'_member'])
                data,network=fetch_member(remote,info)
                path.parent.mkdir(parents=True,exist_ok=True)
                tmp=path.with_suffix('.partial');tmp.write_bytes(data);tmp.replace(path)
                updated[key]=dict(sha256=digest(path),bytes=len(data),network_bytes=network)
            return row,updated
        if (DATA/'downloads/stop-request').exists():
            print('Graceful download stop requested',flush=True)
            return
        # Network/CPU only; no GPU parallelism. Coordinator writes integrity atomically.
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures=[pool.submit(fetch_row,row) for row in selected]
            for i,future in enumerate(as_completed(futures)):
                row,updated=future.result();records.update(updated)
                write(DATA/'downloads/integrity.json',records)
                print(f'download {i+1}/{len(selected)} {row["performance"]}',flush=True)
    write(DATA/'downloads/summary.json',dict(planned_compressed_bytes=total, downloaded_bytes=sum(v['network_bytes'] for v in records.values()),
          disk_bytes=sum(v['bytes'] for v in records.values()),files=len(records),complete=not limit))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','download']);p.add_argument('--limit',type=int)
    a=p.parse_args()
    freeze() if a.action=='freeze' else download(a.limit)
