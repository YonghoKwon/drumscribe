import numpy as np

from backend.app.practice.file_alignment import needs_precise, precise_alignment, reconcile_alignment, verify_recording


def test_unclassified_percussion_supports_timing_across_a_sparse_tail():
    notes = [(tick, 'kick' if tick % 4 == 0 else 'snare') for tick in range(0, 32, 2)]
    notes += [(tick, 'side_stick') for tick in range(36, 64, 8)]
    score = dict(notation=dict(bpm=120, bars=[dict(ticks=16, bpm=120)]*4),
                 events=[dict(grid_tick=tick, instrument=name) for tick, name in notes])
    played = [dict(onset=1 + tick/8, instrument='claves' if name == 'side_stick' else name)
              for tick, name in notes]
    result = precise_alignment(score, dict(events=played, duration=10))
    assert result['confident']
    assert np.allclose(result['times'], [1, 3, 5, 7, 9], atol=.03)
    for note in played:
        note['instrument'] = 'claves'
    assert not precise_alignment(score, dict(events=played, duration=10))['confident']


def test_fallback_checks_interior_bar_lines_and_allows_missing_fast_map():
    precise = dict(confident=True, ticks=[0, 16, 32], times=[1., 3., 5.])
    assert reconcile_alignment(dict(confident=False), precise)['confident']
    assert reconcile_alignment(dict(times=[1., 3.1, 5.]), precise)['confident']
    assert not reconcile_alignment(dict(times=[1., 3.5, 5.]), precise)['confident']


def test_written_tempo_and_meter_changes_are_not_clock_slips():
    score = dict(notation=dict(bpm=120, bars=[dict(ticks=16, bpm=120), dict(ticks=12, bpm=90)]))
    fast = dict(ticks=[0, 16, 28], times=[1., 3., 5.], confident=True)
    assert not needs_precise(score, fast)
    assert needs_precise(score, dict(fast, times=[1., 3.1, 5.5]))


def test_confident_mismatched_tempo_requires_independent_boundary_agreement():
    score = dict(notation=dict(bpm=120))
    fast = dict(ticks=[0, 16, 32], times=[1., 3.5, 6.], confident=True)
    assert needs_precise(score, fast)
    assert verify_recording(score, [], 22050, fast, dict(fast, method='precise'))['confident']
    precise = dict(fast, method='precise', times=[1., 3.58, 6.])
    assert not verify_recording(score, [], 22050, fast, precise)['confident']
