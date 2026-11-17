"""Known-delay/noise loopback, manual and full unchanged C performance gates."""
import json,subprocess,math
import numpy as np
from scripts.round10_common import *
from scripts.round10_measure import synthetic,pairs

def main():
    result=subprocess.run(['node','tests/calibration_test.mjs'],check=True,capture_output=True,text=True)
    evidence=json.loads(result.stdout);write(OUT/'calibration-unit.json',evidence)
    rows=[]
    for r in evidence['rows']:
        sr,delay=r['sr'],r['delayMs'];cal=r['automatic']['latencyMs']
        measured=synthetic(SEEDS_C[0],sr,delay,cal,noise=.0001)
        dest=OUT/'calibration-delayed'/str(SEEDS_C[0])/str(sr)/str(delay)
        gold=read(dest/'gold.json');output=read(dest/'output.json');truth=sorted(t for t,_,_ in gold['sounds'])
        predicted=output['target'];matched=pairs(truth,[h['time'] for h in predicted]);offset_errors=[]
        for i,j in matched:
            phase=(truth[i]-2)*gold['bpm']/60;nearest=math.floor(phase*4+.5)/4
            expected=(phase-nearest)*60000/gold['bpm']
            offset_errors.append(predicted[j]['offset_ms']-expected)
        error=abs(float(np.mean(offset_errors))) if offset_errors else float('inf')
        row=dict(sample_rate=sr,delay_ms=delay,calibration_ms=cal,latency_estimation_error_ms=abs(cal-delay),mean_offset_error_ms=error,
                 mean_offset_samples=len(offset_errors),
                 known_delay_pass=error<=3,T1=measured['T1'])
        row['pass']=error<=3 and all(v['pass'] for v in row['T1'].values())
        rows.append(row);write(OUT/'calibration.json',rows)
    progress('C 합성 검증',f'25/60ms·44.1/48kHz 지연 보정 4조건 측정. 알려진 지연 오차와 보정 후 T1을 분리 보고. C1 PASS {sum(r["pass"] for r in rows)}/4.',
             'C1은 지연 오차뿐 아니라 보정 뒤 T1 전 조건까지 통과해야 PASS. 미달은 FAIL.')

if __name__=='__main__':main()
