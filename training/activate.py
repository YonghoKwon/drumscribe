"""Install the internally selected checkpoint; keep original default until gates."""
import json
import shutil
import subprocess
from training.common import ROOT, read, write, digest


def main():
    path=ROOT/'training/selection.json'
    subprocess.run(['git','ls-files','--error-unmatch','training/selection.json','docs/verification/round-04-internal.json'],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['git','diff','--quiet','HEAD','--','training/selection.json','docs/verification/round-04-internal.json'],check=True)
    selected=read(path);source=ROOT/selected['checkpoint']
    if digest(source/'model.safetensors')!=selected['weights_sha256']:raise RuntimeError('Selected checkpoint changed')
    dest=ROOT/'var/models/finetune/selected';dest.mkdir(parents=True,exist_ok=True)
    for name in ('model.safetensors','config.json','adt_config.yaml'):
        tmp=dest/(name+'.tmp');shutil.copyfile(source/name,tmp);tmp.replace(dest/name)
    config=read(ROOT/'docs/runtime-config.json')
    config.update(transcription_checkpoint='original',finetune_checkpoint=dest.relative_to(ROOT).as_posix(),
                  finetune_sha256=selected['weights_sha256'],finetune_postprocessing=selected['postprocessing'])
    write(ROOT/'docs/runtime-config.json',config)
    print('Original remains default. Commit runtime config before final evaluation.',flush=True)


if __name__=='__main__':main()
