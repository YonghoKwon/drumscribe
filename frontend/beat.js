import {BeatClock,BeatPlan,ClickScheduler,median,countLabel} from './timing-engine.mjs';
import {savePractice,showPractice,silenceSummary,trainingOptions} from './practice-log.mjs';
import {attachCalibration} from './calibration.mjs';
import {attachPedals} from './pedals.mjs';
const $=id=>document.getElementById(id);
let context,node,source,stream,scheduler,plan,clock,frame,timer,running=false,file,taps=[];
const calibration=attachCalibration(document.getElementById('beatSheet'),()=>running);
window.beatTelemetry={onsets:[],paintEvents:[],finished:false};
function error(e){$('beatError').textContent=e.name==='NotAllowedError' ? '브라우저 설정에서 마이크를 허용하거나 녹음 파일을 선택해 주세요.' : e.message||String(e);$('beatError').hidden=false;}
async function action(fn){try{$('beatError').hidden=true;await fn();}catch(e){if(running)await stop();else{stream?.getTracks().forEach(t=>t.stop());if(context&&context.state!=='closed')await context.close();context=null;}error(e);}}
function busy(){for(const id of ['beatStartBar','beatBpm','beatTap','beatGrid','beatMode','beatMeter','beatLead','beatSoundBars','beatSilentBars','beatFile','beatMic'])$(id).disabled=running;$('beatPlay').disabled=running||!file;$('beatStop').disabled=!running;}
function tap(){const now=performance.now();if(taps.length&&now-taps.at(-1)>3000)taps=[];taps.push(now);taps=taps.slice(-9);
  $('beatTapHint').textContent=`${taps.length}번 · 4번 이상 일정하게 눌러 주세요`;
  if(taps.length>=4){const intervals=taps.slice(1).map((v,i)=>v-taps[i]);$('beatBpm').value=Math.max(20,Math.min(400,60000/median(intervals))).toFixed(1);$('beatTarget').textContent=$('beatBpm').value;}
}
function strip(time){
  const state=clock.snapshot(time),bar=Math.max(0,Math.floor(state.targetBeat/plan.barBeats)),size=plan.barBeats*clock.subdivision;
  let parts=[];for(let i=0;i<=size;i++){const x=24+i*592/size;parts.push(`<line x1="${x}" x2="${x}" y1="16" y2="72"/><text x="${x}" y="91">${i<size?countLabel(i,clock.subdivision):''}</text>`);}
  for(const hit of clock.hits.slice(-48)){if(hit.beat<bar*plan.barBeats||hit.beat>=(bar+1)*plan.barBeats)continue;const fraction=(hit.time-clock.startTime)*clock.targetBpm/60-bar*plan.barBeats;parts.push(`<circle cx="${24+fraction/plan.barBeats*592}" cy="45" r="5" data-status="${hit.status}"/>`);}
  $('beatStrip').innerHTML=parts.join('');
}
function paint(){if(!running)return;const now=context.currentTime,state=clock.snapshot(now),count=plan.now(Math.max(now,plan.at(plan.first).time));
  $('beatCurrent').textContent=state.bpm.toFixed(1);$('beatCount').textContent=count.label;$('beatBar').textContent=count.lead?`준비 ${count.bar+plan.leadBars+1}마디`:`${count.measure}마디`;
  $('beatStatus').textContent=count.lead?'준비 마디를 세고 있어요':state.lost?'박 흐름을 잃었어요 · 다음 타격에서 다시 확인해요':count.silent?'클릭을 끊었어요 · 내 박자를 이어가세요':'고르게 치고 있는지 보고 있어요';
  const latest=clock.hits.at(-1);if(latest){$('beatOffset').textContent=`${Math.abs(latest.offset_ms).toFixed(0)}ms ${latest.status==='ok'?'맞음':latest.offset_ms<0?'빠름':'늦음'}`;$('beatOffset').dataset.direction=latest.offset_ms<0?'early':'late';$('beatRatio').textContent=(clock.summary().ok_ratio*100).toFixed(1)+'%';}
  strip(now);const pending=window.beatTelemetry.onsets.filter(h=>!h.painted);for(const h of pending)h.painted=true;
  if(pending.length)requestAnimationFrame(()=>{for(const h of pending)window.beatTelemetry.paintEvents.push({onsetTime:h.time,paintedAt:context?.currentTime??now});});
  frame=requestAnimationFrame(paint);
}
async function begin(microphone){
  if(running)return;if(calibration.busy)throw new Error('지연 보정이 끝난 뒤 시작해 주세요.');const bpm=Number($('beatBpm').value),lead=Number($('beatLead').value),barBeats=Number($('beatMeter').value),subdivision=Number($('beatGrid').value);
  if(!Number.isFinite(bpm)||bpm<20||bpm>400||!Number.isInteger(lead)||lead<0||lead>4)throw new Error('BPM은 20~400, 준비 마디는 0~4개로 골라 주세요');
  const startBar=Number($('beatStartBar').value);
  if(!Number.isSafeInteger(startBar)||startBar<1)throw new Error('시작 마디를 확인해 주세요');
  const offset=(startBar-1)*barBeats*60/bpm;
  const training=trainingOptions($('beatSoundBars').value,$('beatSilentBars').value);
  if(!microphone&&!file)throw new Error('녹음 파일을 골라 주세요');
  context=new AudioContext({latencyHint:'interactive',sampleRate:44100});await context.resume();await context.audioWorklet.addModule('/live-worklet.mjs');
  node=new AudioWorkletNode(context,'drum-onsets');const mute=context.createGain();mute.gain.value=0;node.connect(mute).connect(context.destination);
  if(microphone){stream=await navigator.mediaDevices.getUserMedia(calibration.constraints());source=context.createMediaStreamSource(stream);await calibration.configure(node,stream,context);}
  else{source=context.createBufferSource();source.buffer=await context.decodeAudioData(await file.arrayBuffer());if(offset>=source.buffer.duration)throw new Error('시작 마디가 녹음 길이를 벗어났어요');}
  const startTime=context.currentTime+.2+lead*barBeats*60/bpm;
  clock=new BeatClock({bpm,startTime,subdivision,barBeats,mode:$('beatMode').value});plan=new BeatPlan({bpm,startTime,startBar,subdivision,barBeats,leadBars:lead,audible:$('beatClick').checked,...training});
  scheduler=new ClickScheduler(context,plan,time=>node.port.postMessage({type:'click',time}));
  window.beatTelemetry={onsets:[],paintEvents:[],finished:false,sampleRate:context.sampleRate,startTime};
  node.port.onmessage=e=>{if(!running||e.data.type!=='onsets')return;for(const onset of e.data.events){const hit=clock.hit(onset);if(hit)window.beatTelemetry.onsets.push({...onset});}};
  source.connect(node);running=true;busy();$('beatSummary').hidden=true;$('beatTarget').textContent=bpm;
  if(!microphone){source.connect(context.destination);source.start(startTime,offset);source.onended=()=>{if(running)action(stop);};}
  await context.resume();
  timer=setInterval(()=>{plan.audible=$('beatClick').checked;scheduler.pump();},25);scheduler.pump();paint();
}
function results(){
  const summary=clock.summary();$('beatSummary').hidden=false;$('beatSummaryText').textContent=`${summary.hits}타격 · 맞음 ${(summary.ok_ratio*100).toFixed(1)}% · 평균 ${summary.mean_ms.toFixed(1)}ms · BPM ${summary.tempo_start.toFixed(1)} → ${summary.tempo_end.toFixed(1)}`;
  const trace=clock.trace,min=Math.min(clock.targetBpm,...trace.map(x=>x.bpm))-3,max=Math.max(clock.targetBpm,...trace.map(x=>x.bpm))+3;
  const duration=Math.max(1,(trace.at(-1)?.time??clock.startTime)-clock.startTime);
  $('beatTempo').innerHTML=`<text x="8" y="16">${max.toFixed(1)} BPM</text><text x="8" y="154">${min.toFixed(1)}</text><text x="48" y="176">0초</text><text x="570" y="176">${duration.toFixed(1)}초</text><polyline points="${trace.map(t=>`${48+(t.time-clock.startTime)/duration*560},${150-(t.bpm-min)/(max-min)*125}`).join(' ')}"/>`;
  const bins=Array.from({length:11},()=>0);for(const h of clock.hits)bins[Math.max(0,Math.min(10,Math.floor((h.offset_ms+110)/20)))]++;
  const top=Math.max(1,...bins);$('beatHistogram').innerHTML=bins.map((n,i)=>`<rect x="${25+i*55}" y="${145-n/top*120}" width="42" height="${n/top*120}"/><text x="${25+i*55}" y="164">${i===0?'≤-90':i===10?'≥90':-100+i*20}</text><text x="${25+i*55}" y="${138-n/top*120}">${n}</text>`).join('');
  $('beatPositions').replaceChildren(...summary.positions.map(p=>{const el=document.createElement('span');el.textContent=`${countLabel(p.position,clock.subdivision)}: ${p.mean_ms==null?'—':p.mean_ms.toFixed(1)+'ms'} (${p.count})`;return el;}));
  const silent=silenceSummary(clock,plan);$('beatSilentResult').textContent=`클릭 끊김 구간 ${silent.hits}타격 · 맞음 ${silent.ratio==null?'—':(silent.ratio*100).toFixed(1)+'%'}`;
  return summary;
}
async function stop(){if(!running)return;running=false;clearInterval(timer);cancelAnimationFrame(frame);scheduler.stop();try{source.stop?.();}catch{}source.disconnect();stream?.getTracks().forEach(t=>t.stop());node.port.postMessage({type:'stop'});node.disconnect();results();window.beatTelemetry.finished=true;window.beatTelemetry.summary=clock.summary();await context.close();context=null;busy();await savePractice('beat','악보 없이',clock,plan,plan.startBar,plan.startBar+Math.floor((clock.hits.at(-1)?.beat||0)/plan.barBeats));await showPractice(beatLog);$('beatStatus').textContent='이번 연습을 마쳤어요';}
$('beatTap').onclick=tap;$('beatBpm').oninput=()=>{$('beatTarget').textContent=$('beatBpm').value;};
$('beatFile').onchange=()=>{file=$('beatFile').files[0];useMic=!file;$('beatFileName').textContent=file?.name||'';busy();};
let transportBusy=false,useMic=true;
async function transport(fn){
  if(transportBusy)return;transportBusy=true;
  try{await action(fn);}finally{transportBusy=false;}
}
$('beatPlay').onclick=()=>transport(()=>begin(useMic=false));
$('beatMic').onclick=()=>transport(()=>begin(useMic=true));
$('beatStop').onclick=()=>transport(stop);
attachPedals($('beatSheet'),command=>transport(async()=>{
  const wasRunning=running;
  if(running)await stop();
  if(command==='toggle'&&wasRunning)return;
  if(command==='next'||command==='previous'){
    const start=$('beatStartBar');
    start.value=Math.max(1,Number(start.value)+(command==='next'?1:-1));
    $('beatBar').textContent=start.value+'마디';
    if(!wasRunning)return;
  }
  await begin(useMic);
}));
window.addEventListener('pagehide',()=>{if(running){running=false;clearInterval(timer);stream?.getTracks().forEach(t=>t.stop());context?.close();}});
window.beatTest={begin,stop,tap,results,calibration,get clock(){return clock;},get plan(){return plan;},get context(){return context;},get running(){return running;}};

$('beatLogReload').onclick=()=>action(()=>showPractice($('beatLog')));action(()=>showPractice($('beatLog')));

