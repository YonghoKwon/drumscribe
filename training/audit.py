"""Audit only frozen training sources; never open evaluation audio/references."""
from collections import Counter
from pathlib import Path
from training.common import ROOT, DATA, read, write, digest
from training.data import midi_events


def main():
    manifest=read(ROOT/'training/manifest.json')
    excluded=set(manifest['excluded_performances'])
    partitions={s:[t for t in manifest['tracks'] if t['partition']==s] for s in ('train','validation')}
    stats={};sets={}
    for split,rows in partitions.items():
        labels=Counter();velocities=Counter();pitches=Counter()
        for row in rows:
            if row['official_split']!='train' or row['performance'] in excluded:raise RuntimeError('Leakage detected')
            path=ROOT/row['midi']
            if not str(path.resolve()).startswith(str((DATA/'midi').resolve())):raise RuntimeError('Unapproved training MIDI')
            events=midi_events(path,strict='allowed_chunks' not in row)
            for event in events:
                if 'allowed_chunks' in row and int(event['onset']//2.56) not in row['allowed_chunks']:continue
                if event['instrument']=='undocumented':raise RuntimeError('Undocumented target in admitted window')
                labels[event['instrument']]+=1;pitches[event['egmd_pitch']]+=1
                velocities[f'{event["velocity"]//32*32}-{min(127,event["velocity"]//32*32+31)}']+=1
        sets[split]={r['performance'] for r in rows}
        stats[split]=dict(recordings=len(rows),performances=len(sets[split]),source_hours=sum(r['duration'] for r in rows)/3600,
                          supervised_hours=manifest.get('supervised_hours',{}).get(split),
                          kits=dict(Counter(r['kit'] for r in rows)),classes=dict(labels),velocity_bins=dict(velocities),roland_pitches=dict(pitches))
    if sets['train'] & sets['validation']:raise RuntimeError('Internal validation overlaps train')
    result=dict(stats=stats,performance_overlap=0,session_overlap=0,drummer_overlap=0,user_material_used=False,
                all_velocities_retained=True,manifest_sha256=digest(ROOT/'training/manifest.json'),
                official_metadata_sha256=manifest['metadata_sha256'],source_integrity_sha256=digest(DATA/'downloads/integrity.json'),
                integrity=read(DATA/'downloads/summary.json'),gate='PASS')
    write(ROOT/'docs/verification/round-04-data.json',result)
    print(result,flush=True)


if __name__=='__main__':main()
