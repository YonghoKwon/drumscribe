import hashlib
from evaluation.integrity import reference_hash_matches


def test_frozen_byte_hash_accepts_only_checkout_line_endings(tmp_path):
    lf=b'[\n  {"onset":0.0,"velocity":1}\n]\n'
    crlf=lf.replace(b'\n',b'\r\n')
    p=tmp_path/'reference.json'
    for original,current in ((lf,crlf),(crlf,lf),(lf,lf),(crlf,crlf)):
        p.write_bytes(current)
        assert reference_hash_matches(p,hashlib.sha256(original).hexdigest())
    for changed in (lf.replace(b'0.0',b'0.1'),lf.replace(b'  {',b' {'),lf.replace(b'"velocity":1',b'"velocity":0')):
        p.write_bytes(changed)
        assert not reference_hash_matches(p,hashlib.sha256(lf).hexdigest())
        assert not reference_hash_matches(p,hashlib.sha256(crlf).hexdigest())
