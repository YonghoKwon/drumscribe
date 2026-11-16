"""Recheck actual prepared training inputs against the committed exclusion list."""
from training.common import ROOT, DATA, read, write, digest


def main():
    manifest=read(ROOT/'training/manifest.json')
    prepared=read(DATA/'downloads/prepared.json')
    source={t['audio']:t for t in manifest['tracks']}
    checks={}
    evaluation=set()
    for path,sha in manifest['frozen_manifests'].items():
        assert digest(ROOT/path)==sha,'Frozen evaluation manifest changed'
        evaluation.update(t['performance'] for t in read(ROOT/path)['tracks'] if 'performance' in t)
    assert evaluation==set(manifest['excluded_performances'])
    assert len(prepared['tracks'])==len(source)
    for track in prepared['tracks']:
        original=source[track['original_audio']]
        for key in ('performance','partition','official_split','midi','allowed_chunks','drummer','session'):
            assert track[key]==original[key],key
        assert track['official_split']=='train'
        for key in ('audio','midi','stem'):
            if key in track:
                assert (ROOT/track[key]).resolve().is_relative_to(DATA.resolve()),key
        if track.get('stem'):assert digest(ROOT/track['stem'])==track['stem_sha256']
    for key in ('performance','session','drummer'):
        sets={s:{t[key] for t in prepared['tracks'] if t['partition']==s} for s in ('train','validation')}
        checks[key+'_train_validation_overlap']=len(sets['train']&sets['validation'])
        if key=='performance':
            checks['train_evaluation_overlap']=len(sets['train']&evaluation)
            checks['validation_evaluation_overlap']=len(sets['validation']&evaluation)
    backing=read(ROOT/'training/backing.json')
    sets={s:{t['song'] for t in backing['tracks'] if t['partition']==s} for s in ('train','validation')}
    checks['backing_train_validation_overlap']=len(sets['train']&sets['validation'])
    checks['backing_evaluation_overlap']=len((sets['train']|sets['validation'])&set(backing['excluded_songs']))
    assert all(value==0 for value in checks.values()),checks
    result=dict(gate='PASS',counts=checks,evaluation_performances=len(evaluation),prepared_recordings=len(prepared['tracks']),
                user_material_used=False,all_inputs_dataset_scoped=True,prepared_source_metadata_exact=True,
                manifest_sha256=digest(ROOT/'training/manifest.json'),prepared_sha256=digest(DATA/'downloads/prepared.json'),
                backing_sha256=digest(ROOT/'training/backing.json'),scope='Every performance excludes every kit and fragment; source metadata and all prepared input paths checked; stem SHA verified; no user song/PDF/video accessed by this audit')
    write(ROOT/'docs/verification/round-04-leakage.json',result);print(result,flush=True)


if __name__=='__main__':main()
