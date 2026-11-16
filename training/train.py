"""Small-LR full-model BF16 training; atomic resumable optimizer/RNG checkpoints."""
import argparse
import gc
import json
import math
import random
import shutil
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from training.common import ROOT, SOURCE, BASE, CONFIG, read, write, digest, assert_idle
from training.data import chunk_index, batch
from training.progress import update


def initialize(cfg):
    import torch
    sys.path.insert(0,str(SOURCE))
    from adt_transcriber import ADTTranscriber
    torch.set_num_threads(4)
    torch.manual_seed(cfg['seed']);random.seed(cfg['seed'])
    torch.cuda.set_per_process_memory_fraction(cfg['cuda_allocator_limit_gib']*1024**3/torch.cuda.get_device_properties(0).total_memory)
    torch.backends.cudnn.benchmark=False
    # Start on CPU; no second original model in GPU memory.
    helper=ADTTranscriber.from_pretrained(str(BASE),device='cpu')
    helper.model.to('cuda')
    return helper


def loss_for(model, record, stem=False):
    import torch
    wav,tokens=batch(record,stem)
    wav,tokens=wav.cuda(),tokens.cuda()
    with torch.autocast('cuda',dtype=torch.bfloat16):
        return model(src=wav,tgt=tokens[:,:-1],tgt_mask=None,tgt_padding_mask=None,labels=tokens[:,1:])


def validate(model, records):
    import torch
    model.eval();values=[]
    with torch.no_grad():
        for r in records:
            assert_idle()
            value=float(loss_for(model,r))
            if r['track'].get('stem'):
                value=.5*(value+float(loss_for(model,r,stem=True)))
            if not math.isfinite(value): raise RuntimeError('Nonfinite validation NLL')
            values.append(value)
    return sum(values)/len(values)


def save(path, model, optimizer, state, rng):
    import torch
    temp=path.with_suffix('.tmp')
    torch.save(dict(model=model.state_dict(),optimizer=optimizer.state_dict(),state=state,
                    python_rng=random.getstate(),sampler_rng=rng.getstate(),torch_rng=torch.get_rng_state(),
                    cuda_rng=torch.cuda.get_rng_state_all(),config_sha256=digest(CONFIG),
                    manifest_sha256=digest(ROOT/'training/manifest.json'),
                    prepared_sha256=state['prepared_sha256']),temp)
    temp.replace(path)
    write(path.with_suffix('.json'),dict(step=state['step'],total=state['total'],attempt=state['attempt'],
          baseline_nll=state['baseline_nll'],best_nll=state['best_nll'],val_history=state['val_history'],
          recent_loss=sum(state['losses'][-10:])/len(state['losses'][-10:]) if state['losses'] else None,
          seconds_per_step=sum(state['seconds'][-100:])/len(state['seconds'][-100:]) if state['seconds'] else None,
          windows_vram_samples=state.get('windows_vram_samples',[]),config_sha256=digest(CONFIG),
          manifest_sha256=digest(ROOT/'training/manifest.json')))


def export(model, path):
    from safetensors.torch import save_file
    path.mkdir(parents=True,exist_ok=True)
    # GPU remains one model; CPU copy freed on function exit.
    save_file({k:v.detach().cpu().contiguous() for k,v in model.state_dict().items()},str(path/'model.safetensors'))
    for name in ('config.json','adt_config.yaml'):
        shutil.copyfile(BASE/name,path/name)


def run(smoke=False, resume=False, max_steps=None, attempt=0):
    import torch
    from training.common import order
    cfg=read(CONFIG);manifest=read(ROOT/'training/manifest.json')
    if not smoke:
        from training.common import DATA
        manifest=read(DATA/'downloads/prepared.json')
    from training.input_guard import validate_inputs
    validate_inputs(manifest)
    prepared_sha = digest(ROOT/'training/manifest.json' if smoke else DATA/'downloads/prepared.json')
    if smoke:
        manifest={**manifest,'tracks':[t for s in ('train','validation') for t in [r for r in manifest['tracks'] if r['partition']==s][:8]]}
    for t in manifest['tracks']:
        if not (ROOT/t['audio']).exists() or not (ROOT/t['midi']).exists():
            raise RuntimeError('Missing frozen training member: '+t['audio'])
    train=chunk_index(manifest,'train');val=chunk_index(manifest,'validation')
    val.sort(key=lambda r:order(r['track']['audio']+':'+str(r['start'])))
    val=val[:cfg['validation_chunks']]
    if not train or not val:raise RuntimeError('Empty partition')
    out=ROOT/('var/models/finetune/smoke' if smoke else f'var/models/finetune/run{attempt or ""}')
    out.mkdir(parents=True,exist_ok=True)
    helper=initialize(cfg);model=helper.model
    torch.cuda.reset_peak_memory_stats()
    optimizer=torch.optim.AdamW(model.parameters(),lr=cfg['learning_rates'][attempt],weight_decay=cfg['weight_decay'])
    rng=random.Random(cfg['seed'])
    planned=math.ceil(len(train)*cfg['epochs']/cfg['gradient_accumulation'])
    steps=cfg['smoke_steps'] if smoke else min(max_steps or planned,planned)
    state=dict(step=0,total=steps,attempt=attempt,best_nll=None,baseline_nll=None,stale=0,losses=[],seconds=[],val_history=[],windows_vram_samples=[])
    state['prepared_sha256'] = prepared_sha
    path=out/'last.pt'
    if resume and path.exists():
        ck=torch.load(path,map_location='cpu',weights_only=False)
        if ck['config_sha256']!=digest(CONFIG) or ck['manifest_sha256']!=digest(ROOT/'training/manifest.json') or ck.get('prepared_sha256')!=prepared_sha:
            raise RuntimeError('Resume configuration or manifest changed')
        model.load_state_dict(ck['model']);optimizer.load_state_dict(ck['optimizer']);state=ck['state']
        random.setstate(ck['python_rng']);rng.setstate(ck['sampler_rng']);torch.set_rng_state(ck['torch_rng'])
        torch.cuda.set_rng_state_all([r.cpu() for r in ck['cuda_rng']]);del ck
        print(f'Resumed optimizer step {state["step"]}',flush=True)
    if state['baseline_nll'] is None:
        state['baseline_nll']=state['best_nll']=validate(model,val)
        print('Original internal validation NLL',state['baseline_nll'],flush=True)
        save(path,model,optimizer,state,rng)
    total_weight=sum(x['weight'] for x in train)
    weights=[.5/len(train)+.5*r['weight']/total_weight for r in train]
    next_report=time.monotonic();started=time.perf_counter()
    for step in range(state['step']+1,state['total']+1):
        if step>state['total']:break
        assert_idle();begin=time.perf_counter();model.train();optimizer.zero_grad(set_to_none=True)
        records=rng.choices(train,weights=weights,k=cfg['gradient_accumulation'])
        values=[]
        for record in records:
            use_stem=bool(record['track'].get('stem')) and rng.random()<.5
            loss=loss_for(model,record,use_stem)
            if not torch.isfinite(loss):raise RuntimeError('Nonfinite training loss')
            values.append(float(loss.detach()));(loss/cfg['gradient_accumulation']).backward()
        grad=torch.nn.utils.clip_grad_norm_(model.parameters(),cfg['max_grad_norm'])
        if not torch.isfinite(grad):raise RuntimeError('Nonfinite gradient norm')
        optimizer.step();torch.cuda.synchronize()
        seconds=time.perf_counter()-begin
        state['step']=step;state['losses'].append(sum(values)/len(values));state['seconds'].append(seconds)
        memory=torch.cuda.max_memory_reserved();allocated=torch.cuda.max_memory_allocated()
        if memory>cfg['gpu_budget_gb']*1_000_000_000:raise RuntimeError('GPU memory budget exceeded')
        if step%10==0:
            print(json.dumps(dict(step=step,total=state['total'],loss=state['losses'][-1],seconds=seconds,
                                 max_reserved_bytes=memory,max_allocated_bytes=allocated)),flush=True)
        if step==1 or step%250==0:
            from training.memory import check
            dedicated=check(cfg)
            state.setdefault('windows_vram_samples',[]).append(dict(step=step,dedicated_bytes=dedicated))
            print('Windows dedicated VRAM sample',dedicated,flush=True)
        due=step%cfg['validation_steps']==0 or step==state['total']
        if due:
            current=validate(model,val);state['val_history'].append(dict(step=step,nll=current))
            if current<state['best_nll']:
                state['best_nll']=current;state['stale']=0
                export(model,out/'best')
            else:state['stale']+=1
            print('internal validation',step,current,'best',state['best_nll'],flush=True)
        if step%cfg['checkpoint_steps']==0 or due:
            save(path,model,optimizer,state,rng)
        if time.monotonic()>=next_report or due:
            mean=sum(state['seconds'])/len(state['seconds']);eta=datetime.now()+timedelta(seconds=(state['total']-step)*mean)
            update('A' if smoke else 'B',f'{"100-step smoke" if smoke else "Detached BF16 training"}; attempt={attempt}; latest checkpoint `{path.relative_to(ROOT).as_posix()}`',
                   step=step,total=state['total'],loss=state['losses'][-1],validation=state['best_nll'],eta=eta.strftime('%Y-%m-%d %H:%M KST'))
            next_report=time.monotonic()+900
        # Re-estimate on representative full data, reserving 25% for validation.
        if not smoke and step==100:
            mean=sum(state['seconds'])/len(state['seconds'])
            hours=state['total']*mean/3600/0.75
            if hours>cfg['max_gpu_hours']:
                original_total=state['total'];state['total']=max(step,int(cfg['max_gpu_hours']*3600*.75/mean))
                update('B',f'본 데이터 속도 {mean:.4f}s/step, 원래 {original_total}steps/{hours:.2f}h; 축소 {state["total"]}steps/24h 이내로 진행.',
                       immediate='실측 본 학습 예상이24h 초과하여 사전 승인 규칙대로 규모 축소. 기준·정답·게이트 변경 없음.',step=step,total=state['total'])
        if not smoke and due and state['stale']>=cfg['early_stopping_patience']:break
    seconds=state['seconds'];losses=state['losses'];trim=seconds[10:] or seconds
    result={**state,'seconds_per_step':sum(trim)/len(trim),'max_reserved_bytes':torch.cuda.max_memory_reserved(),
            'max_allocated_bytes':torch.cuda.max_memory_allocated(),'elapsed_this_process':time.perf_counter()-started,
            'first10_loss':sum(losses[:10])/len(losses[:10]),'last10_loss':sum(losses[-10:])/len(losses[-10:]),
            'train_chunks':len(train),'validation_chunks':len(val),'full_plan_steps':planned,
            'model_sha256':digest(out/'best/model.safetensors') if (out/'best/model.safetensors').exists() else None}
    write(out/'result.json',result)
    print('RESULT',json.dumps({k:v for k,v in result.items() if k not in ('losses','seconds')}),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true');p.add_argument('--resume',action='store_true')
    p.add_argument('--max-steps',type=int);p.add_argument('--attempt',type=int,default=0)
    a=p.parse_args();run(a.smoke,a.resume,a.max_steps,a.attempt)
