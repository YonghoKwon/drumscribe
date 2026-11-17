"""Precommitted freeze barrier and one-shot confirmation. Never reselects."""
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from scripts.round07_pdf_eval import write,digest
from scripts.round07_protect import inspect

FREEZE=runtime.ROOT/'docs/ai/results/ROUND-07-freeze.json'
LEDGER=runtime.VAR/'qa/round07/confirmation-ledger.json'
PATHS=[*[str(p.relative_to(runtime.ROOT)).replace('\\','/') for p in (runtime.ROOT/'backend/app/scores').glob('*.py')],
       'backend/app/practice/compare.py','frontend/live-engine.mjs','frontend/live-worklet.mjs','frontend/live.js','frontend/scores.js',
       'scripts/round07_pdf_eval.py','scripts/round07_live_eval.mjs','scripts/round07_live_prepare.py','scripts/round07_precise.py','scripts/round07_acceptance.py','scripts/round07_final.py']


def git(*args):return subprocess.check_output(['git',*args],cwd=runtime.ROOT,text=True).strip()


def canonical_digest(path):return hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def freeze():
    if LEDGER.exists() or FREEZE.exists():raise RuntimeError('Freeze/confirmation already exists; never replace it')
    subprocess.run(['git','diff','--exit-code','HEAD','--',*PATHS],cwd=runtime.ROOT,check=True)
    for path in PATHS:git('ls-files','--error-unmatch',path)
    data=dict(code_commit=git('rev-parse','HEAD'),branch=git('branch','--show-current'),created_at=datetime.now(timezone.utc).isoformat(),
              code_hash_policy='SHA256 of UTF-8 bytes with CRLF normalized to LF; git diff must also be clean',
              files={p:canonical_digest(runtime.ROOT/p) for p in PATHS},references=inspect(),
              data_roles=dict(development='shutdown Lv1/2, cheongrok Lv1/2, gaehwa Lv1/2/3, self-made',confirmation='pichailban Lv1/2/3, one pass after this code commit',robustness='all other PDFs, no ZIP'))
    write(FREEZE,data);print(json.dumps(data,ensure_ascii=False,indent=2))


def barrier():
    data=json.loads(FREEZE.read_text(encoding='utf-8'))
    if git('branch','--show-current')!='feat/round-07-pdf-live':raise RuntimeError('Wrong branch')
    if Path.cwd().resolve()!=runtime.ROOT.resolve():raise RuntimeError('Use only the designated ROUND-07 worktree')
    subprocess.run(['git','merge-base','--is-ancestor',data['code_commit'],'HEAD'],check=True)
    subprocess.run(['git','diff','--exit-code',data['code_commit'],'--',*data['files']],check=True)
    assert {p:canonical_digest(runtime.ROOT/p) for p in data['files']}==data['files'],'Frozen code changed'
    assert inspect()==data['references'],'Frozen reference changed'
    return data


def confirmation():
    if LEDGER.exists():raise RuntimeError('Confirmation already started; refuse before opening any confirmation input')
    freeze=barrier()
    # Validate all required local inputs before consuming the one-shot ledger.
    from scripts.round07_acceptance import run,OUT as ACCEPTANCE
    from scripts.round07_live_prepare import real,stem,SOURCE
    from scripts.round07_precise import precise_for
    pairs=[('pichailban',level) for level in (1,2,3)]
    for song,level in pairs:
        assert stem(song,level).is_file()
        assert (SOURCE/song/f'lv{level}/round06/clock/reference-overlay.json').is_file()
    state=dict(confirmation_started=True,completed=False,code_commit=freeze['code_commit'],started_at=datetime.now(timezone.utc).isoformat(),phase='PDF UI/P1/P2/P4',rows=[])
    LEDGER.parent.mkdir(parents=True,exist_ok=True)
    with LEDGER.open('x',encoding='utf-8') as f:json.dump(state,f,ensure_ascii=False,indent=2)
    try:
        pdf_rows=run(pairs)
        for song,level in pairs:
            state.update(phase=f'Lv{level} same-audio precise and L2/L4');write(LEDGER,state)
            precise_for(song,level)
            primary=real(song,level,current_precise=True)
            mix=real(song,level,mix=True)
            row=dict(song=song,level=level,label='확인용, 1회',pdf=next(r for r in pdf_rows if r['level']==level),live=primary,mix_reference_only=mix)
            state['rows'].append(row);write(LEDGER,state)
        barrier();state.update(completed=True,phase='complete',finished_at=datetime.now(timezone.utc).isoformat());write(LEDGER,state)
        write(runtime.ROOT/'docs/verification/round-07-confirmation.json',state)
    except BaseException as exc:
        state.update(phase='interrupted; do not rerun completed inputs',error=f'{type(exc).__name__}: {exc}');write(LEDGER,state);raise
    print('Confirmation complete; no settings or implementation may be reselected',flush=True)


if __name__=='__main__':
    if sys.argv[1:]==['freeze']:freeze()
    elif sys.argv[1:]==['check']:print(barrier()['code_commit'])
    elif sys.argv[1:]==['confirmation']:confirmation()
    else:raise SystemExit('Use freeze, check, or confirmation. Confirmation refuses a second run.')
