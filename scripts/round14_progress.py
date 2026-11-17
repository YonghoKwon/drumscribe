"""Write and verify Korean UTF-8 without PowerShell's legacy stdin encoding."""
import argparse
from datetime import datetime
from pathlib import Path
from scripts.round14_common import progress


def main():
    p=argparse.ArgumentParser();p.add_argument('--repair',action='store_true')
    p.add_argument('--stage',default='진행 확인');p.add_argument('--evidence',default='PREP 정답 미열람')
    p.add_argument('--next',default='구현 및 측정 계속');a=p.parse_args()
    if a.repair:
        path=Path('docs/ai/progress/ROUND-14.md')
        s='''# ROUND-14 진행

| 시각 (KST) | 단계 | 확인한 내용 | 다음 작업 |
|---|---|---|---|
| 2026-11-17T20:02:37 | 시작 | 지시서 원문 cfc3a7b 커밋·푸시, blob 03eb0ade2e5afb6577118b3b7da1a992faf7b41f 불변. PREP 정답 미열람. | Leland 조사와 기존 출력 해시 확보 |
| 2026-11-17T20:09:51 | 구현 중 | 기존 M1 12/60, 14/64, 45/88 재현. H 쉼표 4+8마디, 독립 성부·공통 x축, 짧은 기둥 확인. 조정 중 M1 70/70, 64/64, 88/88. 958f367 푸시. | 합성 검증과 그림 대조 |
'''
        path.write_text(s,encoding='utf-8',newline='\n')
        assert path.read_bytes().decode('utf-8')==s and '진행'.encode('utf-8') in path.read_bytes()
        progress('한글 인코딩 복구','PowerShell stdin에서 물음표로 바뀐 초기 진행 문서를 Python UTF-8 소스에서 재작성, 한국어 코드점과 바이트 검증 완료.','이후 진행·결과는 Python 소스 파일에서만 작성')
    else:progress(a.stage,a.evidence,a.next)
    print(datetime.now().isoformat(),Path('docs/ai/progress/ROUND-14.md').read_text(encoding='utf-8'))


if __name__=='__main__':main()
