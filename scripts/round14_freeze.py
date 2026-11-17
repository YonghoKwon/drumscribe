"""Freeze all tracked implementation bytes and prediction/source hashes."""
from datetime import datetime,timezone
from pathlib import Path
import subprocess
from scripts.round14_common import OUT,FILES,SOURCE,write,sha,load,progress


def main():
    assert not subprocess.check_output(['git','status','--porcelain'],text=True).strip(),'Commit implementation before freeze'
    files=subprocess.check_output(['git','ls-files'],text=True).splitlines()
    implementation={p:sha(Path(p)) for p in files if not p.startswith('docs/')}
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    write(OUT/'freeze.json',dict(frozen_at=datetime.now(timezone.utc).isoformat(),implementation_commit=commit,
        implementation_files=implementation,predictions={k:sha(OUT/'final'/f'{k}.score.json') for k in FILES},
        source_sha256={k:sha(SOURCE/n) for k,n in FILES.items()},instruction_blob=subprocess.check_output(['git','hash-object','docs/ai/instructions/ROUND-14.md'],text=True).strip()))
    progress('구현 동결',f'{commit} 커밋과 전체 구현 파일·예측·원본 SHA256 고정. 이후 구현 조정·재선택 금지. PREP 정답 미열람.','M1/G1/M3 증거 감사 후 PREP 완료 표식 확인, M2 한 번')
    print(commit,flush=True)


if __name__=='__main__':main()
