"""Before main training, exclude WHOLE performances with undocumented Roland notes."""
import csv
import math
from collections import Counter
from training.common import ROOT, DATA, CONFIG, read, write, digest, order


def main():
    if (ROOT/'var/models/finetune/run/last.pt').exists():raise RuntimeError('Cannot change data after main training starts')
    original=read(ROOT/'training/manifest.json')
    audit=read(ROOT/'training/midi-audit.json')
    bad=audit['excluded_performances']
    good=set(audit['eligible_documented_performances'])
    metadata=list(csv.DictReader((ROOT/'evaluation/datasets/egmd/downloads/e-gmd-v1.0.0.csv').open(encoding='utf-8')))
    cfg=read(CONFIG);chosen=[]
    for split,hours in [('train',cfg['target_train_hours']),('validation',cfg['target_validation_hours'])]:
        candidates=[r for r in metadata if r['split']=='train' and r['id'] in good and (r['drummer']==cfg['validation_drummer'])==(split=='validation')]
        candidates.sort(key=lambda r:order(r['audio_filename']))
        elapsed=short=0
        for row in candidates:
            seconds=float(row['duration'])
            if seconds<20 and short>=hours*360:continue
            chosen.append(dict(partition=split,performance=row['id'],drummer=row['drummer'],session=row['session'],kit=row['kit_name'],official_split=row['split'],
                               audio_member=row['audio_filename'],midi_member=row['midi_filename'],
                               audio='evaluation/datasets/finetune/audio/'+row['audio_filename'],midi='evaluation/datasets/finetune/midi/'+row['midi_filename'],duration=seconds))
            elapsed+=seconds
            if seconds<20:short+=seconds
            if elapsed>=hours*3600:break
        if elapsed<hours*3600:raise RuntimeError('Not enough documented-mapping source hours')
    previous=ROOT/'training/quality-exclusions.json'
    initial_sha=read(previous)['original_manifest_sha256'] if previous.exists() else digest(ROOT/'training/manifest.json')
    quality=dict(original_manifest_sha256=initial_sha,unknown_pitches=sorted({p for pitches in bad.values() for p in pitches}),excluded_performances=bad,
                 eligible_documented_performances=sorted(good),
                 all43_kits_checked=True,midi_audit_sha256=digest(ROOT/'training/midi-audit.json'),
                 policy='Before main training: audit all43 official-train kit MIDI variants and reject whole performances containing any pitch outside FIX-A EGMD_PITCH in any variant; include no alternative kit/segment of rejected performances. Do not remove individual notes or weak hits. Refill to20h by original hash order from fully audited clean performances, official train only.',
                 official_mapping_source='https://magenta.tensorflow.org/datasets/groove#drum-mapping',
                 reason='Official Roland table does not document39/54/56; do not guess GM semantics. No evaluation performance or score was inspected.')
    write(ROOT/'training/quality-exclusions.json',quality)
    updated={**original,'tracks':chosen,'selection':original['selection']+'; plus documented-pitch quality exclusion before main training',
             'quality_exclusions_sha256':digest(ROOT/'training/quality-exclusions.json'),
             'hours':{s:sum(t['duration'] for t in chosen if t['partition']==s)/3600 for s in ('train','validation')},
             'counts':dict(Counter(t['partition'] for t in chosen))}
    write(ROOT/'training/manifest.json',updated)
    n=sum(math.ceil(t['duration']/2.56) for t in chosen if t['partition']=='train')
    print(dict(hours=updated['hours'],counts=updated['counts'],chunks=n,steps=math.ceil(n*3/4),quality_excluded=len(bad)),flush=True)


if __name__=='__main__':main()
