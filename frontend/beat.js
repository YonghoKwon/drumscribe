import {BeatPlan,ClickScheduler,median} from './timing-engine.mjs?v=round-b1';
import {TempoFollower} from './tempo-follow.mjs?v=round-b1';
import {showPractice,trainingOptions} from './practice-log.mjs?v=round-b2';
import {attachCalibration} from './calibration.mjs?v=round-b1-audio';
import {attachPedals} from './pedals.mjs';
import {forCapture,forPlayback} from './audio-session.mjs';
import {MAX_SECONDS,against,barAt,barStates,chart,clockText,encodeWav,farFromTarget,joinBlocks,level,logEntry,momentAt,recordingId,restNote,scoreHeadline,scoreMeasures,startText} from './beat-report.mjs?v=round-b3';
import {createMeasureMap} from './measure-map.mjs?v=round-b2';
import {createScoreView,loadScore} from './beat-score.mjs?v=round-w1';
import {attach,edition,request} from './edition.mjs?v=round-w1';

const $=id=>document.getElementById(id);
const SVG='http://www.w3.org/2000/svg';
const MODE_KEY='drumscribe.beat.mode',BAND_KEY='drumscribe.beat.band';
const HINTS={live:'치면서 지금 빠르기를 바로 봐요.',practice:'치는 동안은 아무 판정도 보여 주지 않아요. 끝낸 뒤 결과를 봐요.'+edition.practiceHint};
const NOTICES={hidden:'화면이 가려져 거기까지 분석했어요',mic:'마이크가 끊겨 거기까지 분석했어요',full:'10분이 되어 거기까지 분석했어요'};

// `take` is the recording on screen; `recent` the one made or chosen in this page.
let session=null,take=null,recent=null,result=null,withSound=false,scores=[],taps=[],generation=0,starting=false;
let position=0,seeking=null,dragging=null,frame=0; // the moment being looked at, in seconds of the recording
const calibration=attachCalibration($('beatSheet'),()=>Boolean(session));

function show(screen){
  document.body.dataset.screen=screen;
  for(const el of document.querySelectorAll('[data-view-of]'))el.hidden=el.dataset.viewOf!==screen;
  for(const el of document.querySelectorAll('[data-show]'))el.hidden=!el.dataset.show.split(' ').includes(screen);
  if(screen!=='result')$('player').pause();
  document.querySelector('main').scrollTop=0;
}
// The browser's own errors are English: say it in Korean and keep the original small behind it.
function showError(e,fallback='문제가 생겼어요. 다시 시도해 주세요.'){
  const message=e.message||String(e);
  const known=e.name==='NotAllowedError'?'브라우저 설정에서 마이크를 허용하거나 녹음 파일로 분석해 주세요.':
    e.name==='NotFoundError'?'마이크를 찾지 못했어요. 녹음 파일로 분석할 수 있어요.':
    e.name==='InvalidStateError'&&/audiosession/i.test(message)?'마이크를 켜지 못했어요. 페이지를 새로고침한 뒤 다시 시작해 주세요.':
    /[가-힣]/.test(message)?message:null;
  $('beatError').textContent=known??fallback;
  if(known===null){const original=document.createElement('small');original.textContent=` (${message})`;$('beatError').append(original);}
  $('beatError').hidden=false;
}
const clearError=()=>{$('beatError').hidden=true;};

// ---------------------------------------------------------------- setup

const mode=()=>document.querySelector('[name=beatModeChoice]:checked').value;
const chosenScore=()=>scores.find(s=>s.id===$('beatScore').value);
const chosenId=id=>scores.some(s=>s.id===id)?id:'';
function hints(){
  $('beatModeHint').textContent=HINTS[mode()];
  $('beatTargetHint').textContent=mode()==='live'&&!$('beatBpm').value?'목표 BPM을 넣으면 더 정확해요. 비워 두면 처음 친 빠르기를 기준으로 삼아요.':
    mode()==='practice'&&!$('beatBpm').value?'비워 두면 내가 친 빠르기를 기준으로 봐요.':'';
  const band=$('beatBand').checked,live=mode()==='live';
  $('beatBandHint').textContent=live?'드럼만 골라서 분석해요. 끝낸 뒤 분석에만 쓰고, 실시간 숫자에는 적용되지 않아요.':'드럼만 골라서 분석해요. 분석이 조금 더 걸려요.';
  $('sheetBand').textContent=!band?'반주 없이 드럼만 들려주세요.':live?'반주와 함께 쳐도 끝낸 뒤 분석은 드럼만 골라서 봐요. 실시간 숫자는 반주 소리에 흔들릴 수 있어요.':'반주는 함께 들려도 돼요. 드럼만 골라서 분석해요.';
}
for(const input of document.querySelectorAll('[name=beatModeChoice]'))input.onchange=()=>{try{localStorage.setItem(MODE_KEY,mode());}catch{}hints();};
try{const saved=localStorage.getItem(MODE_KEY);if(saved)document.querySelector(`[name=beatModeChoice][value="${saved}"]`).checked=true;}catch{}
try{$('beatBand').checked=edition.band&&localStorage.getItem(BAND_KEY)==='1';}catch{}
$('beatBand').onchange=()=>{try{localStorage.setItem(BAND_KEY,$('beatBand').checked?'1':'0');}catch{}hints();};
$('beatBpm').oninput=hints;
$('beatScore').onchange=()=>{const score=chosenScore();if(score?.bpm)$('beatBpm').value=Number(score.bpm.toFixed(1));hints();};
$('beatTap').onclick=()=>{
  const now=performance.now();if(taps.length&&now-taps.at(-1)>3000)taps=[];taps.push(now);taps=taps.slice(-9);
  $('beatTapHint').textContent=`${taps.length}번 · 4번 이상 일정하게 눌러 주세요`;
  if(taps.length>=4){$('beatBpm').value=Math.max(20,Math.min(400,60000/median(taps.slice(1).map((v,i)=>v-taps[i])))).toFixed(1);hints();}
};
async function loadScores(){
  const response=await request('/api/practice-scores');if(!response.ok)throw new Error('악보 목록을 불러오지 못했어요');
  scores=await response.json();
  $('beatScore').replaceChildren(new Option('악보 없이',''),...scores.map(s=>new Option(`${s.title} (${s.kind})`,s.id)));
}
function options(){
  const raw=$('beatBpm').value,target=raw===''?null:Number(raw);
  if($('beatBpm').validity.badInput||target!==null&&!(target>=20&&target<=400))throw new Error('BPM은 20~400으로 넣어 주세요');
  const score=chosenScore();
  return {target,scoreId:score?.id||null,title:score?.title||'악보 없이',meter:Number($('beatMeter').value),band:$('beatBand').checked};
}

// ---------------------------------------------------------------- recording

async function start(){
  if(session||starting)return;
  starting=true;clearError();
  let context,stream;
  try{
    if(calibration.busy)throw new Error('지연 보정이 끝난 뒤 시작해 주세요.');
    const chosen=options(),watch=mode()==='live';
    const lead=Number($('beatLead').value),clicking=$('beatClick').checked;
    if(!Number.isInteger(lead)||lead<0||lead>4)throw new Error('준비 마디는 0~4개로 골라 주세요');
    const training=trainingOptions($('beatSoundBars').value,$('beatSilentBars').value);
    if((clicking||lead)&&!chosen.target)throw new Error('클릭이나 준비 마디를 쓰려면 목표 BPM을 넣어 주세요');
    if(!isSecureContext||!navigator.mediaDevices?.getUserMedia)throw new Error('마이크를 쓰려면 https 주소로 열어야 해요. 녹음 파일로는 분석할 수 있어요.');
    if(!window.AudioWorkletNode)throw new Error('이 브라우저는 소리 분석을 지원하지 않아요. 최신 Safari나 Chrome에서 열어 주세요.');
    forCapture();
    context=new AudioContext({latencyHint:'interactive',sampleRate:44100});await context.resume();
    await context.audioWorklet.addModule(new URL('./live-worklet.mjs?v=round-b1',import.meta.url));
    await context.audioWorklet.addModule(new URL('./calibration-worklet.mjs',import.meta.url));
    stream=await navigator.mediaDevices.getUserMedia(calibration.constraints());
    const source=context.createMediaStreamSource(stream),mute=context.createGain();mute.gain.value=0;mute.connect(context.destination);
    const capture=new AudioWorkletNode(context,'calibration-capture'),onsets=new AudioWorkletNode(context,'drum-onsets');
    capture.connect(mute);onsets.connect(mute);
    await calibration.configure(onsets,stream,context);
    const startTime=context.currentTime+.2+(lead?lead*chosen.meter*60/chosen.target:0);
    const run={context,stream,source,capture,onsets,chosen,watch,blocks:[],began:context.currentTime,follower:null,trace:[],factor:1};
    if(watch)run.follower=new TempoFollower({target:chosen.target,clickStart:clicking?startTime:null});
    if(clicking||lead){
      run.plan=new BeatPlan({bpm:chosen.target,startTime,barBeats:chosen.meter,leadBars:lead,audible:clicking,...training});
      run.clicks=new ClickScheduler(context,run.plan,time=>onsets.port.postMessage({type:'click',time}));
    }
    capture.port.onmessage=e=>{
      run.blocks.push(e.data);
      const loud=level(e.data.samples);$('recordLevel').style.width=`${loud*100}%`;$('recordLevel').parentElement.setAttribute('aria-valuenow',Math.round(loud*100));
    };
    onsets.port.onmessage=e=>{if(session===run&&run.follower&&e.data.type==='onsets')for(const onset of e.data.events)run.follower.hit(onset);};
    source.connect(capture);source.connect(onsets);
    session=run;
    stream.getAudioTracks()[0].addEventListener('ended',()=>{if(session===run)stop('mic');});
    context.onstatechange=()=>{if(session===run&&context.state!=='running')stop('mic');};
    run.timer=setInterval(()=>tick(run),100);
    if(run.clicks){run.pump=setInterval(()=>run.clicks.pump(),25);run.clicks.pump();}
    for(const id of ['liveHalf','liveDouble'])$(id).setAttribute('aria-pressed','false');
    $('recordLevel').style.width='0';
    show(watch?'live':'recording');tick(run);
    navigator.wakeLock?.request('screen').then(lock=>{if(session===run)run.lock=lock;else lock.release();}).catch(()=>{});
  }catch(e){
    stream?.getTracks().forEach(t=>t.stop());context?.close().catch(()=>{});
    if(!calibration.busy)forPlayback();
    showError(e,'마이크를 켜지 못했어요. 다시 시작해 주세요.');
  }finally{starting=false;}
}

function release(run){
  clearInterval(run.timer);clearInterval(run.pump);run.clicks?.stop();
  run.context.onstatechange=null;run.onsets.port.postMessage({type:'stop'});
  run.source.disconnect();run.capture.disconnect();run.onsets.disconnect();
  run.stream.getTracks().forEach(t=>t.stop());run.lock?.release().catch(()=>{});
  run.context.close().catch(()=>{});
}

async function stop(reason){
  const run=session;if(!run)return;
  session=null;release(run);forPlayback();
  const samples=joinBlocks(run.blocks,run.context.sampleRate);
  const blob=new Blob([encodeWav(samples,run.context.sampleRate)],{type:'audio/wav'});
  begin(blob,`박자점검-${new Date().toISOString().slice(0,19).replace(/[T:]/g,'-')}.wav`,run.chosen,NOTICES[reason]||'',!run.watch);
  take.factor=run.factor;
  if(samples.length<run.context.sampleRate)fail('분석하기엔 짧아요','1초도 녹음되지 않았어요.');
  else await analyse();
}

function tick(run){
  if(session!==run)return;
  const now=run.context.currentTime,elapsed=now-run.began;
  $('recordElapsed').textContent=$('liveElapsed').textContent=clockText(elapsed);
  if(elapsed>=MAX_SECONDS){stop('full');return;}
  if(run.follower)paintLive(run,now);
}

function paintLive(run,now){
  const s=run.follower.snapshot(now);
  $('liveBpm').textContent=s.bpm===null?'—':String(Math.round(s.bpm));
  $('liveBpm').parentElement.toggleAttribute('data-resting',s.resting);
  $('liveBpm').parentElement.toggleAttribute('data-empty',s.bpm===null);
  const word=$('liveWord'),text=s.resting?'쉬는 중':s.label||'';
  if(word.textContent!==text)word.textContent=text;
  word.dataset.tone=s.resting?'wait':s.state==='good'?'good':/fast/.test(s.state)?'fast':/slow/.test(s.state)?'slow':'wait';
  $('liveSteady').textContent=s.resting||!s.started?'':s.steadyLabel;
  $('liveRef').textContent=s.referenceKind==='target'?`목표 ${s.reference}`:s.reference===null?'기준을 잡는 중':`내가 친 빠르기 ${s.reference} 기준`;
  $('liveClick').textContent=$('beatClick').checked&&s.clickOffsetMs!==null&&!s.resting?`클릭보다 ${Math.abs(s.clickOffsetMs)}ms ${s.clickOffsetMs<0?'빠름':'늦음'}`:'';
  if(s.bpm!==null&&!s.resting)run.trace.push({now,bpm:s.bpm});
  while(run.trace.length&&now-run.trace[0].now>30)run.trace.shift();
  paintTrace(run.trace,s.reference,now);
}

function node(name,attributes,text){
  const el=document.createElementNS(SVG,name);
  for(const [key,value] of Object.entries(attributes))el.setAttribute(key,value);
  if(text!==undefined)el.textContent=text;
  return el;
}

function paintTrace(trace,reference,now){
  const svg=$('liveTrace'),width=svg.clientWidth||300,height=svg.clientHeight||150;
  svg.setAttribute('viewBox',`0 0 ${width} ${height}`);
  const centre=reference??trace.at(-1)?.bpm;
  if(!centre){svg.replaceChildren();return;}
  // A passing wild reading must not squash the rest: the scale stops at 15%.
  const reach=Math.min(centre*.15,Math.max(centre*.08,...trace.map(p=>Math.abs(p.bpm-centre)*1.1)));
  const y=bpm=>height/2-Math.max(-reach,Math.min(reach,bpm-centre))/reach*(height/2-10),x=t=>36+(1-(now-t)/30)*(width-42);
  const parts=[];
  if(reference)parts.push(node('rect',{class:'band',x:36,width:width-42,y:y(reference*1.02),height:y(reference*.98)-y(reference*1.02)}));
  for(const bpm of [centre*1.05,centre,centre*.95])parts.push(node('text',{x:4,y:y(bpm)+4},String(Math.round(bpm))));
  let line=[],last=null;
  const flush=()=>{if(line.length>1)parts.push(node('polyline',{class:'pace',points:line.join(' ')}));line=[];};
  for(const p of trace){if(last!==null&&p.now-last>.5)flush();line.push(`${x(p.now).toFixed(1)},${y(p.bpm).toFixed(1)}`);last=p.now;}
  flush();svg.replaceChildren(...parts);
}

function liveFactor(value){
  if(!session?.follower)return;
  session.factor=session.factor===value?1:value;session.trace=[];
  session.follower.setFactor(session.factor);
  $('liveHalf').setAttribute('aria-pressed',String(session.factor===.5));
  $('liveDouble').setAttribute('aria-pressed',String(session.factor===2));
}

// ---------------------------------------------------------------- analysis

// `keep`: ask the PC to keep the sound. `kept`: true, false, or null while nobody has said.
function begin(blob,name,chosen,notice='',keep=true){
  keep&&=edition.keeps;
  if(recent)URL.revokeObjectURL(recent.url);
  recent={blob,name,chosen,notice,url:URL.createObjectURL(blob),factor:1,countIn:'auto',near:false,band:chosen.band,startBar:null,logId:null,
    recordingId:recordingId(),keep,kept:null};
  use(recent);
}
function use(next){
  take=next;$('player').pause();$('player').muted=false;
  if(take)$('player').src=take.url;else $('player').removeAttribute('src');
}
// A recording kept on the PC, ready to play, save or analyse as it was last time.
function keptTake(row){
  const {settings:s}=row;
  return {blob:null,name:row.name||`박자점검${row.extension}`,notice:'',url:`/api/practice-recordings/${row.id}/audio`,
    chosen:{target:s.target??null,scoreId:s.score_id??null,title:s.title||'악보 없이',meter:s.beats_per_bar??4},
    factor:s.beat_factor??1,countIn:s.count_in??'auto',near:s.near_target??false,band:s.with_band??false,startBar:s.start_bar??null,
    logId:null,recordingId:row.id,keep:true,kept:true};
}
// The answer to an upload can get lost, so ask whether the sound arrived. Undefined when nobody answers.
async function lookUp(id){
  try{
    const response=await request('/api/practice-recordings/'+id,{cache:'no-store',signal:AbortSignal.timeout?.(8000)});
    return response.ok?await response.json():response.status===404?null:undefined;
  }catch{return undefined;}
}
const keptText=current=>!current.keep?'녹음은 이 페이지를 떠나기 전까지 남아 있어요.':
  current.kept?'녹음은 이 PC에 보관했어요. 연습 기록에서 다시 열 수 있어요.':
  '녹음을 이 PC에 보관하지 못했어요. 페이지를 떠나기 전에 저장해 두세요.';

function fail(title,text){
  $('failTitle').textContent=title;$('failText').textContent=text;$('failKept').textContent=keptText(take);$('failPlain').hidden=!take.band;show('failure');
}

async function analyse(){
  const run=++generation,current=take;
  clearError();show('analysing');$('analyseStatus').textContent=edition.sending;
  const stale=()=>run!==generation||take!==current;
  try{
    const form=new FormData();
    // Once the PC has the sound it need not travel again.
    const stored=current.kept===true;
    if(!stored)form.append('file',current.blob,current.name);
    form.append('recording_id',current.recordingId);form.append('keep_recording',current.keep);form.append('title',current.chosen.title.slice(0,240));
    if(current.chosen.target)form.append('target',current.chosen.target);
    if(current.chosen.scoreId)form.append('score_id',current.chosen.scoreId);
    form.append('beats_per_bar',current.chosen.meter);form.append('beat_factor',current.factor);
    form.append('count_in',current.countIn);form.append('near_target',current.near);form.append('with_band',current.band);
    if(current.startBar)form.append('start_bar',current.startBar);
    const response=await request('/api/beat-check',{method:'POST',body:form});
    if(response.status===410&&stored){
      current.kept=null;
      if(!current.blob)throw new Error('보관한 소리가 지워졌어요. 최근 녹음 5개만 보관해요.');
      return analyse();
    }
    if(response.status===404&&current.chosen.scoreId){
      current.chosen={...current.chosen,scoreId:null,title:'악보 없이'};current.startBar=null;
      throw new Error('고른 악보가 지워졌어요. 다시 분석하면 악보 없이 박자만 봐요.');
    }
    if(!response.ok)throw new Error(response.status===429?'다른 분석이 밀려 있어요. 잠시 뒤 다시 분석해 주세요.':
      response.status===413?'파일이 너무 커요. 128MB까지 올릴 수 있어요.':response.status===415?'이 파일 형식은 분석할 수 없어요.':
      '녹음을 보내지 못했어요.');
    const {status_url,recording_id}=await response.json();
    if(!stored)current.kept=recording_id===current.recordingId;
    for(;;){
      await new Promise(resolve=>setTimeout(resolve,500));
      if(stale())return;
      const poll=await request(status_url,{cache:'no-store'});
      if(!poll.ok)throw new Error('분석이 중간에 끊겼어요.');
      const state=await poll.json();
      if(stale())return;
      if(state.status==='failed')throw new Error(state.error||'분석하지 못했어요');
      if(state.status==='done'){result=state.result;break;}
      $('analyseStatus').textContent=state.message??(state.status==='queued'?'순서를 기다리고 있어요':state.stage==='separating'?'드럼 소리만 골라내고 있어요':'박자를 살펴보고 있어요');
    }
    if(result.state!=='ok'){fail('분석하기엔 짧아요','16박 이상, 24타 이상 쳐야 분석할 수 있어요.');return;}
    showResult(result,true);
    await record(current,result);
  }catch(e){
    if(current.keep&&current.kept===null)current.kept=Boolean(await lookUp(current.recordingId))||null;
    if(!stale())fail('분석하지 못했어요',e instanceof TypeError?'서버에 연결하지 못했어요.':e.message);
  }
}

// One log entry per recording: analysing it again replaces the entry. For a kept one the server does that.
async function record(current,shown){
  if(!edition.keeps)return;
  try{
    const response=await request('/api/practice-log',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(logEntry(shown,current.chosen.title,current.kept?current.recordingId:null))});
    if(!response.ok)throw new Error();
    const row=await response.json();
    if(current.logId&&current.logId!==row.id)await request('/api/practice-log/'+current.logId,{method:'DELETE'});
    current.logId=row.id;
  }catch{showError(new Error('연습 기록을 저장하지 못했어요'));}
}

// ---------------------------------------------------------------- result

const item=(tag,text,className)=>{const el=document.createElement(tag);el.textContent=text;if(className)el.className=className;return el;};
function verdict(id,word,key){$(id).textContent=word;$(id).dataset.key=key;}

function showResult(r,sound,note=''){
  result=r;withSound=sound;show('result');
  const score=r.score;
  $('resultMessage').textContent=r.message;
  $('resultNote').textContent=note||[take.notice,take.keep&&!take.kept?keptText(take):''].filter(Boolean).join(' ');
  $('resultFar').hidden=!farFromTarget(r);$('resultNear').hidden=!sound;
  $('resultStart').textContent=startText(r);
  $('resultCountButtons').hidden=!(sound&&r.can_count);
  $('countPlayed').setAttribute('aria-pressed',String(!r.count_in?.count));
  $('countCounted').setAttribute('aria-pressed',String(Boolean(r.count_in?.count)));
  verdict('keepWord',r.keep.label,r.keep.key);
  $('keepNumber').textContent=`${r.reference_kind==='own'?'내 평균 빠르기':r.reference_kind==='score'?'악보 빠르기':`목표 ${r.reference}`} ±2% 안 ${r.keep.percent}%`;
  verdict('evenWord',r.even.label,r.even.key);
  $('evenNumber').textContent=`타격이 내 박에서 보통 ${r.even.ms}ms 벗어남`;
  verdict('trendWord',r.trend.label,r.trend.key);
  $('trendNumber').textContent=`처음 ${r.trend.first_bpm.toFixed(1)} → 끝 ${r.trend.last_bpm.toFixed(1)} BPM`;

  $('chartHint').textContent=`띠는 기준 ±2%, 칠한 곳은 흔들린 구간이에요. 누르거나 옆으로 끌면 ${sound?'거기부터 들려요.':'그때 BPM이 보여요.'}`;
  $('playRow').hidden=!sound;$('resultSave').hidden=!sound;$('factorCard').hidden=!sound;
  // The notice about a score that did not fit asks about the band itself.
  const band=Boolean(r.with_band),asked=!band&&Boolean(score)&&score.state!=='aligned';
  $('resultBand').hidden=!band;$('unmatchedBand').hidden=!(sound&&asked);$('bandCard').hidden=!edition.band||!sound||asked;
  $('bandAsk').textContent=band?'반주 없이 드럼만 쳤나요?':'밴드나 반주 소리가 섞였나요?';
  $('bandGo').textContent=band?'녹음 그대로 다시 분석':'드럼만 골라서 다시 분석';
  showScore(score,sound);
  position=r.curve[0].time;seeking=sound?position:null;
  if(sound&&$('player').readyState)$('player').currentTime=position;
  drawChart();

  $('spotList').replaceChildren(...r.spots.map(spot=>{
    const li=item('li','');li.append(item('span',spot.label));
    if(sound){const button=item('button','듣기','btn');button.type='button';button.setAttribute('aria-label',`${spot.label} 듣기`);button.onclick=()=>playFrom(Math.max(0,spot.start-1));li.append(button);}
    if(measures&&spot.bar_start){
      const link=item('a','악보','btn');link.href='#scoreCard';link.setAttribute('aria-label',`${spot.bar_start}마디를 악보에서 보기`);
      link.onclick=event=>{event.preventDefault();$('scoreCard').scrollIntoView({block:'start'});pickBar(spot.bar_start,{scroll:true});};li.append(link);
    }
    return li;
  }));
  $('spotNote').textContent=!r.spots.length?'크게 흔들린 곳이 없어요.':score?'':'마디는 치기 시작한 곳부터 센 거예요.';

  $('habitList').replaceChildren(...[['kick','킥'],['snare','스네어'],['cymbal','하이햇']].flatMap(([band,name])=>[item('dt',name),item('dd',r.habits[band].label)]));

  $('resultHalf').disabled=sound&&take.factor<=.5;$('resultDouble').disabled=sound&&take.factor>=2;
}

// ---- the take on the score

let measures=null,pickedBar=null,shownBar=null,scoreRun=0;
const barMap=createMeasureMap({cells:$('scoreCells'),scale:$('scoreScale'),legend:$('scoreLegend'),info:barStates,limit:128});
const scoreView=createScoreView($('scorePane'),{onPick:number=>pickBar(number),
  onFail(){$('scorePane').hidden=true;scoreStatus('악보를 그리지 못했어요. 마디 지도만 보여 드려요.');}});
function scoreStatus(text,retry=false){$('scoreStatus').textContent=text;$('scoreRetry').hidden=!retry;}

function showScore(score,sound){
  const aligned=score?.state==='aligned';
  scoreRun++;scoreView.clear();measures=aligned?scoreMeasures(score):null;pickedBar=shownBar=null;
  $('scoreCard').hidden=!aligned;$('unmatchedCard').hidden=!score||aligned;
  offerStartBar(score,sound);
  if(!aligned)return;
  $('scoreRange').textContent=[score.message,restNote(score)].filter(Boolean).join('. ');
  $('scoreHeadline').textContent=measures?scoreHeadline(score):'';
  $('scoreMapBox').hidden=!measures;$('scorePane').hidden=true;$('barDetails').open=!measures;
  $('barList').replaceChildren(...score.bars.map(bar=>{
    const li=item('li',`${bar.bar}마디`);li.append(item('strong',bar.bpm.toFixed(1)));return li;
  }));
  const problems=[score.missing.length?`빠진 것 같은 마디: ${score.missing.join(', ')}`:'',score.extra.length?`더 친 것 같은 마디: ${score.extra.join(', ')}`:''].filter(Boolean);
  $('barProblems').textContent=problems.join(' · ')||'빠지거나 더 친 마디는 안 보여요.';
  $('barCaveat').textContent=problems.length?'앱이 잘못 들었을 수 있어요':'';
  if(!measures){scoreStatus('예전에 저장한 기록이라 마디 지도와 악보는 없어요.');return;}
  barMap.render(measures);
  $('barListen').hidden=!sound;
  pickBar(null);
  void drawScore();
}

async function drawScore(){
  const run=++scoreRun,score=result.score;
  scoreStatus('악보를 불러오고 있어요');
  try{
    const {xml,reason}=await loadScore(score);
    if(run!==scoreRun)return;
    scoreStatus(reason??'');
    if(!xml)return;
    $('scorePane').hidden=false;
    scoreView.show(xml,measures);
    scoreView.play(shownBar);
    // Open where the playing began, not at bars nobody played.
    scoreView.pick(pickedBar);
    scoreView.reveal(pickedBar??score.first_bar);
  }catch(e){
    if(run===scoreRun)scoreStatus(e instanceof TypeError?'서버에 연결하지 못해 악보를 못 불러왔어요.':`${e.message}.`,true);
  }
}
$('scoreRetry').onclick=drawScore;

function pickBar(number,{scroll=false}={}){
  const bar=number===null?null:measures[number-1];
  pickedBar=number;
  $('barPrev').disabled=!(number>1);$('barNext').disabled=number===measures.length;
  $('barListen').disabled=!bar||bar.time===undefined;
  if(!bar)$('barText').textContent='마디를 누르면 그 마디의 빠르기가 보여요.';
  else{
    const [symbol,label]=barStates[bar.state],title=item('strong',`${bar.bar}마디`),state=item('span',`${symbol} ${label}`.trim(),`bar-state state-${bar.state}`);
    const detail=bar.state==='not_played'?'여기는 치지 않았어요':bar.state==='rest'?'칠 음이 없는 마디예요':`마디 전체 ${bar.bpm.toFixed(1)} BPM\n${against(bar.bpm,bar.reference)}`;
    $('barText').replaceChildren(title,' ',state,item('span',detail,'bar-detail'));
  }
  barMap.mark('picked',number);scoreView.pick(number,{scroll});
  // Nothing is sounding: the line and the big number go to the chosen bar too.
  if(bar?.time!==undefined&&$('player').paused)moveTo(bar.time);
}
$('scoreCells').onclick=event=>{const cell=event.target.closest('.result-cell');if(cell)pickBar(Number(cell.dataset.bar),{scroll:true});};
$('barPrev').onclick=()=>pickBar(pickedBar-1,{scroll:true});
$('barNext').onclick=()=>pickBar(pickedBar===null?result.score.first_bar:pickedBar+1,{scroll:true});
$('barListen').onclick=()=>playFrom(measures[pickedBar-1].time);

// Repeating bars cannot be told apart by ear alone, so the player may say where they began.
// In the notice when the score could not be placed, inside the score card when it was.
function offerStartBar(score,sound){
  const form=$('startBarForm'),aligned=score?.state==='aligned',tried=!aligned&&score?.start_bar;
  form.hidden=!(sound&&score);$('unmatchedKeep').hidden=!sound;
  if(sound)$('unmatchedKept').textContent=take.kept?'소리를 파일로도 저장할 수 있어요.':'녹음을 저장해 두면 나중에 다시 분석할 수 있어요.';
  $('unmatchedText').textContent=`악보 결과는 없고 박자만 분석했어요.${sound&&!tried?' 몇 마디부터 쳤는지 넣으면 다시 맞춰 볼게요.':''}`;
  if(form.hidden)return;
  if(aligned)$('scoreCard').append(form);else $('unmatchedKeep').before(form);
  $('startBar').value=aligned?score.first_bar:take.startBar??'';
  $('startBarNote').textContent=tried?`${score.start_bar}마디부터 친 것으로 보기 어려워요. 다른 마디를 넣어 보세요.`:aligned?restNote(score):'';
}

// ---- the pace line and the moment being looked at

function drawChart(){
  const svg=$('resultChart'),width=svg.clientWidth||320,height=svg.clientHeight||220;
  svg.setAttribute('viewBox',`0 0 ${width} ${height}`);
  const c=chart(result,width,height),bottom=height-c.bottom;
  const parts=[];
  for(const t of c.ticks)parts.push(node('line',{class:'grid',x1:c.left,x2:width-c.right,y1:t.y,y2:t.y}),node('text',{x:4,y:t.y+4},String(t.bpm)));
  for(const points of c.bands)parts.push(node('polygon',{class:'band',points}));
  for(const s of c.spots)parts.push(node('rect',{class:'spot',x:s.x,width:s.width,y:c.top,height:bottom-c.top,'data-direction':s.direction}));
  for(const points of c.lines)parts.push(node('polyline',{class:'pace',points}));
  parts.push(node('text',{x:c.left,y:height-6},clockText(c.begin)),node('text',{x:width-c.right,y:height-6,'text-anchor':'end'},clockText(c.end)));
  parts.push(node('line',{class:'head',y1:c.top,y2:bottom,id:'playHead'}),node('circle',{class:'head-dot',r:5,id:'playDot'}));
  svg.replaceChildren(...parts);
  svg.drawn=c;
  svg.setAttribute('aria-valuemin',Math.round(c.begin));svg.setAttribute('aria-valuemax',Math.round(c.end));
  paintMoment();
}

const setText=(id,text)=>{if($(id).textContent!==text)$(id).textContent=text;};
// Everything that shows a moment is written here, from one reading of the time.
function paintMoment(){
  if(!result?.curve||!$('resultChart').drawn)return;
  if(dragging===null)position=seeking??(withSound?$('player').currentTime:position);
  const c=$('resultChart').drawn,moment=momentAt(result,position),x=c.x(position);
  $('playHead').setAttribute('x1',x);$('playHead').setAttribute('x2',x);
  $('playDot').toggleAttribute('hidden',moment.bpm===null);
  if(moment.bpm!==null){$('playDot').setAttribute('cx',x);$('playDot').setAttribute('cy',c.y(moment.bpm));}
  setText('playTime',clockText(position));setText('playBpm',moment.text);setText('playNote',moment.note);
  setText('playBar',moment.bar===null?'':`${moment.bar}마디`);
  const said=`${clockText(position)} ${moment.bpm===null?'박이 끊긴 곳':`${moment.text} BPM, ${moment.note}`}`;
  if($('resultChart').getAttribute('aria-valuetext')!==said){
    $('resultChart').setAttribute('aria-valuenow',Math.round(position));$('resultChart').setAttribute('aria-valuetext',said);
  }
  if(moment.bar!==shownBar){shownBar=moment.bar;if(measures){barMap.mark('now',shownBar);scoreView.play(shownBar);}}
  if(!$('player').paused&&dragging===null)scoreView.follow();
}
function run(){
  cancelAnimationFrame(frame);
  paintMoment();
  if(!$('player').paused)frame=requestAnimationFrame(run);
}

// Moves the line without starting or stopping the sound.
function moveTo(time){
  position=time;
  if(withSound){seeking=time;if($('player').readyState)$('player').currentTime=time;}
  paintMoment();
}
function playFrom(time){scoreView.resume();moveTo(time);$('player').play().catch(playFailed);}
// Leaving the result while it starts to play is not a failure.
const playFailed=e=>{if(e.name!=='AbortError')showError(new Error('이 브라우저에서 녹음을 재생하지 못했어요'));};
$('playToggle').onclick=()=>{const player=$('player');if(player.paused){scoreView.resume();player.play().catch(playFailed);}else player.pause();};
$('player').addEventListener('loadedmetadata',()=>{if(seeking!==null)$('player').currentTime=seeking;});
$('player').addEventListener('seeked',()=>{if(!$('player').seeking)seeking=null;});
for(const type of ['play','pause','ended'])$('player').addEventListener(type,()=>{
  const playing=!$('player').paused;
  $('failListen').textContent=playing?'멈춤':'듣기';
  $('playToggle').classList.toggle('playing',playing);$('playToggle').setAttribute('aria-label',playing?'멈춤':'듣기');
  if(document.body.dataset.screen==='result')run();
});

// Press or drag sideways to read the line; letting go plays from there. A vertical swipe scrolls
// the page: the browser then cancels the press and everything goes back to where it was.
{
  const svg=$('resultChart');
  const at=event=>{const box=svg.getBoundingClientRect();return svg.drawn.time((event.clientX-box.left)*svg.viewBox.baseVal.width/box.width);};
  const drop=()=>{const from=dragging;dragging=null;$('player').muted=false;return from;};
  svg.addEventListener('pointerdown',event=>{
    if(!event.isPrimary||event.button)return;
    dragging={pointer:event.pointerId,from:position};svg.setPointerCapture(event.pointerId);
    $('player').muted=true;position=at(event);paintMoment();
  });
  svg.addEventListener('pointermove',event=>{if(dragging?.pointer===event.pointerId){position=at(event);paintMoment();}});
  svg.addEventListener('pointerup',event=>{
    if(dragging?.pointer!==event.pointerId)return;
    const time=at(event);drop();
    if(withSound)playFrom(time);else moveTo(time);
  });
  svg.addEventListener('pointercancel',event=>{
    if(dragging?.pointer!==event.pointerId)return;
    position=drop().from;paintMoment();
  });
  svg.addEventListener('keydown',event=>{
    const step={ArrowLeft:-1,ArrowDown:-1,ArrowRight:1,ArrowUp:1,PageDown:-10,PageUp:10}[event.key];
    if(!step)return;
    event.preventDefault();event.stopPropagation();
    moveTo(Math.max(svg.drawn.begin,Math.min(svg.drawn.end,position+step)));
  });
}

function save(){
  if(!take)return;
  const link=document.createElement('a');link.href=take.url;link.download=take.name;document.body.append(link);link.click();link.remove();
}
function again(change){Object.assign(take,change);analyse();}
// Where scores are read in the page one may be ready only after the playing: then what is chosen now counts.
function analyseLast(){
  if(edition.rechoose)try{
    const chosen=options();
    if(chosen.scoreId!==take.chosen.scoreId)take.startBar=null;
    take.chosen=chosen;
  }catch(e){showError(e);return;}
  analyse();
}

// ---------------------------------------------------------------- wiring

let opening=0;
async function openLog(row){
  const run=++opening,sound=row.recording_id?await lookUp(row.recording_id):null;
  if(run!==opening||document.body.dataset.screen!=='setup')return;
  // The sound remembers the last try, which may have failed; the result shown is the one to go on from.
  use(sound?{...keptTake(sound),band:Boolean(row.report.with_band),logId:row.id}:null);
  showResult(row.report,Boolean(sound),sound?'지난 연습 기록이에요. 보관한 소리를 다시 들을 수 있어요.':
    '지난 연습 기록이에요. '+(sound===undefined?'소리를 불러오지 못했어요.':row.recording_id?'소리는 지워졌어요. 최근 녹음 5개만 보관해요.':'소리는 남아 있지 않아요.'));
}
// Kept, but there is no result to show: the analysis failed or was never finished.
function openRecording(row){
  opening++;use(keptTake(row));
  fail('결과가 없는 녹음이에요','분석하지 못했거나 도중에 끊긴 녹음이에요.');
}
const refreshLog=()=>edition.keeps&&showPractice($('beatLog'),{open:openLog,openRecording}).catch(showError);
function home(){
  generation++;opening++;clearError();
  if(take!==recent)use(recent);
  show('setup');$('lastTake').hidden=!recent;
  if(recent)$('lastText').textContent=recent.kept?'방금 녹음이 남아 있어요.':`방금 녹음이 남아 있어요. 페이지를 떠나면 사라져요.${edition.rechoose?' 다시 분석하면 지금 고른 악보와 목표 BPM으로 봐요.':''}`;
  hints();refreshLog();
}

$('beatStart').onclick=start;
$('beatStop').onclick=()=>stop();
$('beatHome').onclick=home;
$('beatFile').onchange=()=>{
  const file=$('beatFile').files[0];$('beatFile').value='';
  if(!file||session)return;
  try{clearError();begin(file,file.name,options());analyse();}catch(e){showError(e);}
};
$('liveHalf').onclick=()=>liveFactor(.5);$('liveDouble').onclick=()=>liveFactor(2);
$('failListen').onclick=()=>{const player=$('player');if(player.paused)player.play().catch(playFailed);else player.pause();};
$('failRetry').onclick=()=>analyse();$('lastAnalyse').onclick=analyseLast;$('lastSave').onclick=save;$('failSave').onclick=$('unmatchedSave').onclick=save;$('resultSave').onclick=save;
$('startBarForm').onsubmit=event=>{event.preventDefault();again({startBar:Number($('startBar').value)});};
$('resultHalf').onclick=()=>again({factor:take.factor/2,near:false});
$('resultDouble').onclick=()=>again({factor:take.factor*2,near:false});
$('resultNear').onclick=()=>again({factor:1,near:true});
$('bandGo').onclick=$('unmatchedBandGo').onclick=()=>again({band:!result.with_band});
$('failPlain').onclick=()=>again({band:false});
$('countPlayed').onclick=()=>again({countIn:'played'});
$('countCounted').onclick=()=>again({countIn:'count'});
if(edition.keeps)$('beatLogReload').onclick=refreshLog;

document.addEventListener('visibilitychange',()=>{if(document.hidden&&session)stop('hidden');});
window.addEventListener('pagehide',()=>{if(session){const run=session;session=null;release(run);}});
let resizing;
window.addEventListener('resize',()=>{clearTimeout(resizing);resizing=setTimeout(()=>{if(document.body.dataset.screen==='result')drawChart();},150);});

// Space and Enter belong to a focused control; elsewhere they are the pedal.
document.querySelector('main').addEventListener('keydown',event=>{if([' ','Enter'].includes(event.key)&&event.target.closest('button,summary,a,[role=slider]'))event.stopPropagation();});
attachPedals($('beatSheet'),async command=>{
  const screen=document.body.dataset.screen;
  if(session){if(command==='toggle')await stop();else if(command==='restart'){const run=session;session=null;release(run);await start();}}
  else if(screen==='setup'&&(command==='toggle'||command==='restart'))await start();
});

window.beatTest={start,stop,calibration,get session(){return session;},get running(){return Boolean(session);},get result(){return result;},get take(){return take;}};

attach({
  // The list of scores changed: show it, on the new one when it is named.
  async scoresChanged(id=$('beatScore').value){
    const before=$('beatScore').value;await loadScores();
    $('beatScore').value=chosenId(id);if($('beatScore').value!==before)$('beatScore').onchange();
  }
});
show('setup');hints();refreshLog();loadScores().catch(showError);
