export function silenceSummary(clock,plan){
  const hits=clock.hits.filter(h=>plan.now(h.time).silent);
  return {hits:hits.length,ratio:hits.length?hits.filter(h=>h.status==='ok').length/hits.length:null};
}
export function trainingOptions(sound,silent){
  const soundBars=Number(sound),silentBars=Number(silent);
  if(!Number.isInteger(soundBars)||soundBars<1||soundBars>16||!Number.isInteger(silentBars)||silentBars<0||silentBars>16)throw new Error('클릭 들림은 1~16, 끊김은 0~16마디로 골라 주세요');
  return {soundBars,silentBars};
}
export async function savePractice(screen,title,clock,plan,startBar=1,endBar=1){
  const s=clock.summary(),silent=silenceSummary(clock,plan);
  const response=await fetch('/api/practice-log',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({screen,title,start_bar:startBar,end_bar:endBar,target_bpm:clock.targetBpm,
    ok_ratio:s.ok_ratio,mean_ms:s.mean_ms,hits:s.hits,tempo_start:s.tempo_start,tempo_end:s.tempo_end,silent_ratio:silent.ratio})});
  if(!response.ok)throw new Error('연습 기록을 저장하지 못했어요');return response.json();
}
export async function showPractice(container){
  const response=await fetch('/api/practice-log');if(!response.ok)throw new Error('연습 기록을 불러오지 못했어요');
  const rows=await response.json();container.replaceChildren();
  if(!rows.length){container.textContent='아직 저장된 연습이 없어요';return;}
  const latest=rows[0],same=rows.filter(r=>r.screen===latest.screen&&r.title===latest.title&&r.start_bar===latest.start_bar&&r.end_bar===latest.end_bar).slice(0,20).reverse();
  const trend=document.createElement('p');trend.className='hint';trend.textContent=`${latest.title} ${latest.start_bar}~${latest.end_bar}마디 회차별 맞음: `+same.map(r=>(r.ok_ratio*100).toFixed(1)+'%').join(' → ');container.append(trend);
  for(const row of rows){const p=document.createElement('p'),text=document.createElement('span'),button=document.createElement('button');button.type='button';button.className='btn quiet';button.textContent='삭제';button.setAttribute('aria-label',`${row.title} 연습 기록 삭제`);
    text.textContent=`${new Date(row.date).toLocaleString('ko-KR')} · ${row.screen==='beat'?'박자 점검':'연주 점검'} · ${row.title} ${row.start_bar}~${row.end_bar}마디 · ${row.target_bpm} BPM · 맞음 ${(row.ok_ratio*100).toFixed(1)}% · 평균 ${row.mean_ms.toFixed(1)}ms · BPM ${row.tempo_start.toFixed(1)} → ${row.tempo_end.toFixed(1)}${row.silent_ratio==null?'':` · 끊김 맞음 ${(row.silent_ratio*100).toFixed(1)}%`} `;
    button.onclick=async()=>{if (!confirm(`‘${row.title}’의 이 연습 기록을 삭제할까요?`)) return;button.disabled=true;try{const r=await fetch('/api/practice-log/'+row.id,{method:'DELETE'});if(!r.ok)throw new Error('기록 삭제 실패');await showPractice(container);}catch(e){button.disabled=false;const error=document.createElement('span');error.textContent=e.message;p.append(error);}};
    p.append(text,button);container.append(p);
  }
}
