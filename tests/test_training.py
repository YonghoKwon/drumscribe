"""Verify the actual Roland -> token path against independent evaluation labels."""
import math
import pretty_midi
import pytest
from backend.app.notation.instruments import ADT_PITCH, EGMD_PITCH
from training.data import midi_events, tokens_for, tokenizer
from training.common import ROOT, SOURCE, read
from required_assets import require_asset


@pytest.fixture
def tokenizer_source():
    require_asset(SOURCE / 'modules/midi_tokenizer.py')


def test_roland_training_roundtrip_agrees_with_evaluation(tmp_path, tokenizer_source):
    midi=pretty_midi.PrettyMIDI();drums=pretty_midi.Instrument(0,is_drum=True)
    for i,pitch in enumerate(EGMD_PITCH):
        drums.notes.append(pretty_midi.Note(velocity=1+i*5,pitch=pitch,start=.05+i*.1,end=.09+i*.1))
    midi.instruments.append(drums);path=tmp_path/'all-roland.mid';midi.write(str(path))
    events=midi_events(path)
    decoded=tokenizer().decode(tokens_for(events,0)).tolist()
    assert len(decoded)==len(EGMD_PITCH)
    expected=sorted(drums.notes,key=lambda n:n.start)
    for note, (onset, _, pitch, velocity) in zip(expected, decoded):
        evaluation_label=EGMD_PITCH[note.pitch]
        if evaluation_label=='ride_bell': evaluation_label='ride'
        assert ADT_PITCH[int(pitch)]==evaluation_label
        assert abs(onset-note.start)<.011
        assert int(velocity)==note.velocity  # weak hits retained, including velocity 1


def test_training_boundary_no_duplicate_or_lost_hits(tokenizer_source):
    events=[dict(onset=t,offset=t+.1,pitch=36,velocity=12) for t in (0,2.559,2.56,5.119)]
    tok=tokenizer()
    pieces=[tok.decode(tokens_for(events,s)).tolist() for s in (0,2.56)]
    assert [len(p) for p in pieces]==[2,2]
    assert all(n[3]==12 for p in pieces for n in p)


def test_frozen_split_excludes_every_evaluation_performance_and_session():
    m=read(ROOT/'training/manifest.json')
    sets={s:{t['performance'] for t in m['tracks'] if t['partition']==s} for s in ('train','validation')}
    excluded={t['performance'] for p in (ROOT/'evaluation/datasets').glob('*.json') for t in read(p).get('tracks',[]) if 'performance' in t}
    assert not sets['train'] & sets['validation']
    assert not (sets['train']|sets['validation']) & excluded
    assert set(m['excluded_performances'])==excluded
    assert {t['official_split'] for t in m['tracks']}=={'train'}
    assert {t['drummer'] for t in m['tracks'] if t['partition']=='validation'}=={'drummer3'}
    assert 'drummer3' not in {t['drummer'] for t in m['tracks'] if t['partition']=='train'}
    assert all(t['audio'].startswith('evaluation/datasets/finetune/audio/') and t['midi'].startswith('evaluation/datasets/finetune/midi/') for t in m['tracks'])
    q=read(ROOT/'training/quality-exclusions.json')
    assert not (sets['train']|sets['validation']) & set(q['excluded_performances'])


def test_undocumented_pitch_fails_closed_without_dropping_notes(tmp_path):
    midi=pretty_midi.PrettyMIDI();drums=pretty_midi.Instrument(0,is_drum=True)
    drums.notes=[pretty_midi.Note(1,36,0,.1),pretty_midi.Note(12,54,.2,.3)]
    midi.instruments.append(drums);path=tmp_path/'undocumented.mid';midi.write(str(path))
    with pytest.raises(KeyError):midi_events(path)


def test_complete_clean_chunks_preserve_weak_hits_and_reject_contaminated_guard(tmp_path,monkeypatch,tokenizer_source):
    from training import data
    midi=pretty_midi.PrettyMIDI();drums=pretty_midi.Instrument(0,is_drum=True)
    drums.notes=[pretty_midi.Note(1,36,.1,.2),pretty_midi.Note(80,54,2.6,2.7),pretty_midi.Note(12,46,8.,8.1)]
    midi.instruments.append(drums);path=tmp_path/'mixed.mid';midi.write(str(path))
    track=dict(partition='train',midi=str(path),duration=10.,allowed_chunks=[0,3])
    records=data.chunk_index({'tracks':[track]},'train')
    notes=[n for r in records for n in tokenizer().decode(r['tokens']).tolist()]
    assert len(notes)==2 and sorted(n[3] for n in notes)==[1,12]
    track['allowed_chunks']=[2]  # unknown at2.6s is in preceding full-chunk guard
    with pytest.raises(RuntimeError,match='contamination'):
        data.chunk_index({'tracks':[track]},'train')
