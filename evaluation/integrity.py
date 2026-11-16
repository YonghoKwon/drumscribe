"""Verify historical JSON byte hashes across Git's LF/CRLF checkout conversion.

Only line endings may differ. Whitespace, event values, ordering and labels
must still match the originally frozen SHA256 exactly.
"""
import hashlib


def reference_hash_matches(path, expected):
    data=path.read_bytes()
    lf=data.replace(b'\r\n',b'\n')
    return any(hashlib.sha256(value).hexdigest()==expected
               for value in (data,lf,lf.replace(b'\n',b'\r\n')))
