"""Known-delay/noise loopback, manual and full unchanged C performance gates."""
import json,subprocess
from scripts.round10_common import *
from scripts.round10_measure import synthetic

def main():
    result=subprocess.run(['node','tests/calibration_test.mjs'],check=True,capture_output=True,text=True)
    evidence=json.loads(result.stdout);write(OUT/'calibration-unit.json',evidence)
    rows=[]
    for r in evidence['rows']:
        sr,delay=r['sr'],r['delayMs'];cal=r['automatic']['latencyMs']
        measured=synthetic(SEEDS_C[0],sr,delay,cal,noise=.0001)
        error=abs(cal-delay)
        row=dict(sample_rate=sr,delay_ms=delay,calibration_ms=cal,mean_offset_error_ms=error,
                 known_delay_pass=error<=3,T1=measured['T1'])
        row['pass']=error<=3 and all(v['pass'] for v in row['T1'].values())
        rows.append(row);write(OUT/'calibration.json',rows)
    progress('C 합성 검증',f'25/60ms·44.1/48kHz 지연 보정 4조건 측정. 알려진 지연 오차와 보정 후 T1을 분리 보고. C1 PASS {sum(r["pass"] for r in rows)}/4.',
             'C1은 지연 오차뿐 아니라 보정 뒤 T1 전 조건까지 통과해야 PASS. 미달은 FAIL.')

if __name__=='__main__':main()
