"""Freeze complete supervised chunks with no undocumented notes, plus2.56s guard.

Evaluation-performance exclusion remains WHOLE-performance across every kit.
This source-quality rule never discards individual target notes inside a chunk.
"""
import math
import subprocess
from collections import Counter
from training.common import ROOT, DATA, read, write, digest
from backend.app.notation.instruments import EGMD_PITCH


def main():
    import pretty_midi
    if (ROOT/'var/models/finetune/run/last.pt').exists():raise RuntimeError('Cannot change supervision after main training')
    manifest=__import__('json').loads(subprocess.check_output(['git','show','8f25449:training/manifest.json']))
    unknown_hits=Counter();removed=Counter();hours=Counter();chunks=Counter()
    for track in manifest['tracks']:
        midi=pretty_midi.PrettyMIDI(str(ROOT/track['midi']))
        unknown=[float(n.start) for inst in midi.instruments if inst.is_drum for n in inst.notes if n.pitch not in EGMD_PITCH]
        total=math.ceil(track['duration']/2.56)
        allowed=[]
        for i in range(total):
            start=i*2.56;end=start+2.56
            if any(start-2.56<=onset<end for onset in unknown):
                removed[track['partition']]+=1
            else:
                allowed.append(i);hours[track['partition']]+=min(2.56,max(0,track['duration']-start))/3600
        track['allowed_chunks']=allowed
        chunks[track['partition']]+=len(allowed)
        unknown_hits[track['partition']]+=len(unknown)
    manifest['supervised_hours']=dict(hours);manifest['supervised_chunks']=dict(chunks)
    manifest['source_quality']='Whole2.56s chunks excluded when any non-FIX-A pitch onset lies in[start-2.56,end); retain every hit/velocity in admitted chunks. All evaluation performances and kit variants remain fully excluded.'
    write(ROOT/'training/manifest.json',manifest)
    quality=dict(excluded_performances={},observed_undocumented_performances=read(ROOT/'training/midi-audit.json')['excluded_performances'],
                 policy=manifest['source_quality'],guard_seconds=2.56,unknown_pitches=[39,54,56],
                 excluded_chunks=dict(removed),unknown_hits=dict(unknown_hits),supervised_hours=dict(hours),supervised_chunks=dict(chunks),
                 rationale='Rejecting entire undocumented-note performances left only4.293h of non-validation source, all short fills. Before any main training, instead reject whole contaminated chunks with a full preceding chunk guard. No individual weak target removed, no evaluation score consulted.',
                 all_official_train_kits_audited=True,midi_audit_sha256=digest(ROOT/'training/midi-audit.json'))
    write(ROOT/'training/quality-exclusions.json',quality)
    print(quality | dict(observed_undocumented_performances='see committed list'),flush=True)


if __name__=='__main__':main()
