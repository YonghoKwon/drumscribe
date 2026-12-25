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
// Entries from the tempo check ('analysis') mean something else than the older
// "맞음 %" ones, so the two are never put side by side.
function trendText(rows){
  const latest=rows[0];
  if(latest.kind==='practice')return '';
  if(latest.kind==='analysis'){
    const same=rows.filter(r=>r.kind==='analysis'&&r.title===latest.title).slice(0,10).reverse();
    return `${latest.title} 회차별 ±2% 안: `+same.map(r=>Math.round(r.keep_ratio*100)+'%').join(' → ');
  }
  if(latest.screen==='beat')return '';
  const same=rows.filter(r=>!r.kind&&r.screen===latest.screen&&r.title===latest.title&&r.start_bar===latest.start_bar&&r.end_bar===latest.end_bar).slice(0,20).reverse();
  return `${latest.title} ${latest.start_bar}~${latest.end_bar}마디 회차별 맞음: `+same.map(r=>(r.ok_ratio*100).toFixed(1)+'%').join(' → ');
}
function rowText(row){
  const date=new Date(row.date).toLocaleString('ko-KR');
  if(row.kind==='analysis')return `${date} · 박자 점검 · ${row.title} · ${row.target_bpm?`목표 ${row.target_bpm} · `:''}평균 ${row.bpm_average.toFixed(1)} BPM · ±2% 안 ${Math.round(row.keep_ratio*100)}% · ${row.even_label} · 처음과 끝 ${row.trend_label}${row.spots.length?` · 흔들린 곳 ${row.spots.length}`:''} `;
  if(row.kind==='recording')return `${date} · 박자 점검 · ${row.title} · 결과가 없는 녹음 `;
  if(row.kind==='practice')return `${date} · 연주 점검 · ${row.title} ${row.start_bar}~${row.end_bar}마디 · ${row.ok_ratio==null?'판단하기 어려워요':`맞음 ${(row.ok_ratio*100).toFixed(1)}%`} · ${row.laps}회 · BPM ${row.first_bpm} → ${row.last_bpm} `;
  return `이전 방식 · ${date} · ${row.screen==='beat'?'박자 점검':'연주 점검'} · ${row.title} ${row.start_bar}~${row.end_bar}마디 · ${row.target_bpm} BPM · 맞음 ${(row.ok_ratio*100).toFixed(1)}% · 평균 ${row.mean_ms.toFixed(1)}ms · BPM ${row.tempo_start.toFixed(1)} → ${row.tempo_end.toFixed(1)}${row.silent_ratio==null?'':` · 끊김 맞음 ${(row.silent_ratio*100).toFixed(1)}%`} `;
}
// Kept recordings that no entry names: their analysis failed or never finished.
async function unfinished(rows){
  try{
    const response=await fetch('/api/practice-recordings',{cache:'no-store'});if(!response.ok)return {kept:new Set(),alone:[]};
    const kept=await response.json(),named=new Set(rows.map(row=>row.recording_id));
    return {kept:new Set(kept.map(row=>row.id)),alone:kept.filter(row=>!named.has(row.id)).map(row=>({...row,kind:'recording',title:row.settings.title||'악보 없이'}))};
  }catch{return {kept:new Set(),alone:[]};}
}
// `open(row)` reopens a tempo check result and `openRecording(row)` a sound without one;
// pages without them leave them out.
export async function showPractice(container,{open,openRecording}={}){
  const response=await fetch('/api/practice-log');if(!response.ok)throw new Error('연습 기록을 불러오지 못했어요');
  const entries=await response.json(),{kept,alone}=openRecording?await unfinished(entries):{kept:new Set(),alone:[]};
  const rows=[...entries,...alone].sort((a,b)=>a.date<b.date?1:-1);
  container.replaceChildren();
  if(!rows.length){container.textContent='아직 저장된 연습이 없어요';return;}
  const summary=entries.length?trendText(entries):'';
  if(summary){const trend=document.createElement('p');trend.className='hint';trend.textContent=summary;container.append(trend);}
  for(const row of rows){const p=document.createElement('p'),text=document.createElement('span'),button=document.createElement('button');button.type='button';button.className='btn quiet';button.textContent='삭제';button.setAttribute('aria-label',`${row.title} 연습 기록 삭제`);
    text.textContent=rowText(row)+(kept.has(row.recording_id)?'· 소리 있음 ':'');
    button.onclick=async()=>{if (!confirm(`‘${row.title}’의 이 ${row.kind==='recording'?'녹음을':'연습 기록을'} 삭제할까요?${kept.has(row.recording_id)?' 보관한 소리도 지워져요.':''}`)) return;button.disabled=true;try{const query=row.kind==='practice'?'?job_id='+encodeURIComponent(row.job_id):'';const r=await fetch((row.kind==='recording'?'/api/practice-recordings/':'/api/practice-log/')+row.id+query,{method:'DELETE'});if(!r.ok)throw new Error('기록 삭제 실패');await showPractice(container,{open,openRecording});}catch(e){button.disabled=false;const error=document.createElement('span');error.textContent=e.message;p.append(error);}};
    p.append(text);
    if(open&&row.kind==='analysis'){const again=document.createElement('button');again.type='button';again.className='btn';again.textContent='결과 보기';again.setAttribute('aria-label',`${row.title} 결과 보기`);again.onclick=()=>open(row);p.append(again,' ');}
    if(row.kind==='recording'){const again=document.createElement('button');again.type='button';again.className='btn';again.textContent='녹음 열기';again.setAttribute('aria-label',`${row.title} 녹음 열기`);again.onclick=()=>openRecording(row);p.append(again,' ');}
    if(row.kind==='practice'){
      const link=document.createElement('a');
      link.className='btn';link.textContent='결과 보기';
      link.setAttribute('aria-label',`${row.title} 결과 보기`);
      link.href=`/live.html?job=${encodeURIComponent(row.job_id)}&practice=${encodeURIComponent(row.practice_id)}`;
      p.append(link,' ');
    }
    p.append(button);container.append(p);
  }
}
