import math
from training.common import ROOT, DATA, read, write
from training.progress import update


def main():
    manifest=read(ROOT/'training/manifest.json')
    n=sum(len(t.get('allowed_chunks',range(math.ceil(t['duration']/2.56)))) for t in manifest['tracks'] if t['partition']=='train')
    smoke=read(ROOT/'var/models/finetune/smoke/result.json')
    download=read(DATA/'downloads/summary.json')
    prior_path=ROOT/'docs/verification/round-04-smoke.json'
    prior=read(prior_path) if prior_path.exists() else {}
    smoke_subset=dict(planned_compressed_bytes=4441763145,downloaded_bytes=24279341,disk_bytes=30264944,files=32,complete=False)
    steps=math.ceil(n*3/4)
    hours=steps*smoke['seconds_per_step']/3600
    summary=dict(smoke={k:v for k,v in smoke.items() if k not in ('losses','seconds')},train_chunks=n,
                 planned_steps=steps,optimizer_hours=hours,smoke_subset_download=smoke_subset,latest_source_download_snapshot=download,
                 memory_note='PyTorch allocated/reserved peaks, not total Windows dedicated process VRAM; WDDM nvidia-smi per-process memory unavailable',
                 limitation='Smoke uses first 8 frozen train/validation recordings; not full-data timing or final validation')
    quality=ROOT/'training/quality-exclusions.json'
    if quality.exists():
        summary['smoke_manifest_sha256']='54c100102b00f85d508745aefe3244e318f1a9305059b9fdf4a705c0c7821b7c'
        summary['main_training_manifest_sha256']=__import__('training.common',fromlist=['digest']).digest(ROOT/'training/manifest.json')
        summary['plan_revision']='Before main training: admit only complete2.56s windows without any undocumented onset in the window or preceding2.56s; evaluation performances remain wholly excluded'
    write(ROOT/'docs/verification/round-04-smoke.json',summary)
    update('B',f'데이터 다운로드 중. train20.006h/internal0.505h; {steps} optimizer steps 예정. 다운로드 PID47304, 로그 training-data-20261116-201456.log. 본 학습은 전체 데이터/stem 준비 후 시작.',
           immediate=f'A smoke100 완료: {smoke["seconds_per_step"]:.4f}s/optimizer step(batch1,누적4); reserved1.621GB/allocated1.418GB; loss2.5853→1.5615; 시험부분집합 NLL2.0759→1.3992. 본 계획{steps}steps/3epoch상당/optimizer약{hours:.2f}h(입출력·검증·stem별도). smoke부분집합24,279,341bytes; 당시 병행CPU다운로드 전체 전송량은 미측정. 최근 완료 snapshot {download["downloaded_bytes"]}bytes; 품질제외 뒤 보충 다운로드 중. 24h 이내로 진행, 실제 본 학습 속도도 재측정.')
    print(summary)


if __name__=='__main__':main()
