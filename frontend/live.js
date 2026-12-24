import {listeningPlan} from './listen-plan.mjs?v=round-b1';
import {family} from './live-engine.mjs?v=round-b1';
import {BeatClock,BeatPlan,ClickScheduler} from './timing-engine.mjs?v=round-b1';
import {DisplayTempo} from './display-tempo.mjs?v=round-t3b';
import {FlowFollower} from './performance-engine.mjs?v=round-b1';
import {showPractice,silenceSummary,trainingOptions} from './practice-log.mjs?v=round-ux3';
import {analysisError,newPracticeId,pollPractice,practicePath,practiceRequest,receivePractice,
  recentPractices,rememberPractice,resultAddress,scoreChanged,uploadError} from './practice-request.mjs?v=round-ux3';
import {clearResultView,renderDetails,renderProvisional,renderReport} from './practice-result.mjs?v=round-ux3';
import {attachCalibration} from './calibration.mjs?v=round-b1-audio';
import {attachPedals} from './pedals.mjs';
import {prepareKit} from './acoustic-kit.mjs?v=round-k1';
import {createKitView} from './drum-kit-view.mjs?v=round-k1';
import {forCapture,forPlayback} from './audio-session.mjs';
import {scoreSchedule} from './score-audio.mjs?v=20261120focus';
const $=id=>document.getElementById(id),NS='http://www.w3.org/2000/svg';
let beatClock, displayTempo, referenceTick=0, performanceTick=0;
let beatPlan,clickScheduler,scorePump,scoreGain,clickGain,listening=false,transition=false;
let pendingEnd=false, scrubbing=false, fileStart=0, fileAt=0, lapDeadline=Infinity, decodedFile;
let alignment=null, playbackAlignment=null, alignmentRequest=null;
function mappedFile(){return running&&!listening&&!runOptions.microphone&&!!playbackAlignment;}
function fileBar(number){return playbackAlignment.times[number-1];}
function resetAlignment(message=''){
  alignmentRequest?.abort();alignmentRequest=null;alignment=null;
  $('alignStatus').textContent=message;
  $('alignAgain').disabled=!selectedFile||running;
  $('livePlay').disabled=running||uploading;
}
async function matchFile(refresh=false){
  resetAlignment();
  if(!selectedFile||!reference)return;
  const controller=new AbortController(), file=selectedFile, job=reference.id;
  alignmentRequest=controller;
  const start=performance.now();
  const signal=controller.signal;
  const labels={
    queued:'다른 분석이 끝나기를 기다리는 중',
    decoding:'정밀하게 맞추는 중… 1분쯤 걸려요 · 디코딩 10%',
    transcribing:'정밀하게 맞추는 중… 1분쯤 걸려요 · 채보 30%',
    comparing:'정밀하게 맞추는 중… 1분쯤 걸려요 · 맞춤 85%'
  };
  let stage='light', url=null, polling=false;
  function progress(){
    if(!signal.aborted)$('alignStatus').textContent=(labels[stage]??'악보에 맞추는 중…')+' · '+Math.floor((performance.now()-start)/1000)+'초';
  }
  progress();
  const timer=setInterval(async()=>{
    progress();
    if(!url||polling)return;
    polling=true;
    try{
      const current=await request(url+'?progress=true',{signal});
      if(current&&current!==stage){stage=current;progress();}
    }catch{/* The upload request handles terminal errors. */}
    finally{polling=false;}
  },1000);
  $('alignAgain').disabled=true;
  try{
    const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
    const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
    url='/api/jobs/'+job+'/file-alignment/'+hex;
    let found=refresh?null:await request(url,{signal});
    while(!found){
      const response=await fetch(refresh?url+'?refresh=true':url,{method:'POST',body:file,signal});
      if(response.status===429){
        stage='queued';progress();
        await new Promise(resolve=>setTimeout(resolve,10000));
        if(signal.aborted)return;
        if(!refresh)found=await request(url,{signal});
        continue;
      }
      if(!response.ok)throw new Error('분석 실패');
      found=await response.json();
    }
    if(signal.aborted)return;
    if(found.confident&&found.times.length===barStarts.length+1&&barStarts.every((bar,i)=>Math.abs(found.ticks[i]-bar.tick)<1e-6)){
      alignment=found;
      $('alignStatus').textContent='맞춤 완료 · 녹음 '+found.times[0].toFixed(1)+'초부터 · 빠르기 약 '+Math.round(found.bpm)+' BPM(악보 '+scoreData.notation.bpm+')';
    }else $('alignStatus').textContent='자동 맞춤이 불확실해요. 시작 위치를 직접 조정해 주세요';
  }catch(e){if(!controller.signal.aborted)$('alignStatus').textContent='맞춤 실패 · 시작 위치와 빠르기를 직접 입력해 주세요';}
  finally{clearInterval(timer);if(alignmentRequest===controller){alignmentRequest=null;$('livePlay').disabled=running||uploading;$('alignAgain').disabled=running||uploading;}}
}
async function openAudio(microphone){
  if(microphone)forCapture();else forPlayback();
  ctx=new AudioContext({latencyHint:'interactive',sampleRate:44100});
  const unlock=ctx.createBufferSource();
  unlock.buffer=ctx.createBuffer(1,1,ctx.sampleRate);
  unlock.connect(ctx.destination);unlock.start();
  await resumeAudio(ctx);
  $('livePause').textContent='일시정지';
}
async function resumeAudio(audio,signal){
  signal?.throwIfAborted();
  const failure=new Error('오디오를 다시 시작하지 못했어요. 다시 시도해 주세요.');
  let timeout,cancel;
  const deadline=new Promise((_,reject)=>{
    timeout=setTimeout(()=>reject(failure),3000);
    cancel=()=>reject(signal.reason);
    signal?.addEventListener('abort',cancel,{once:true});
  });
  try{
    await Promise.race([audio.resume(),deadline]);
    if(audio.state!=='running')throw failure;
  }finally{
    clearTimeout(timeout);
    signal?.removeEventListener('abort',cancel);
  }
}
function makeKit(){
  return prepareKit(ctx,scoreGain,$('kitKind').value,scoreData.events.map(e=>e.instrument));
}
function scoreSeconds(number){
  const selected=barStarts[Number($('liveMeasure').value)-1];
  const percent=listening?Number($('rangeSpeed').value):Number($('liveLoopPercent').value);
  const bpm=$('liveLoop').checked?scoreData.notation.bpm*percent/100:Number($('liveStartBpm').value);
  const before=barStarts[number-1]?.seconds??scoreDuration;
  return before*selected.bpm/bpm;
}
let scoreDuration=0, refreshUpcoming=null, selectedRange=false;
const boundedRange=()=>$('liveLoop').checked||$('rangeMode').value==='once';
const lastBar=()=>boundedRange()?Number($('liveEndMeasure').value):barStarts.length;
function syncSettings(){
  const mode=$('rangeMode');
  if($('liveLoop').checked)mode.value='loop';
  else if(mode.value==='loop')mode.value='whole';
  $('rangeBounds').hidden=mode.value==='whole';
  $('repeatSettings').hidden=mode.value!=='loop';
  $('repeatLeadBars').value=$('liveLead').value;
  const first=$('liveMeasure').value,end=$('liveEndMeasure').value;
  $('rangeSummary').textContent=mode.value==='whole'?(first==='1'?'전체':first+'마디부터'):first+'–'+end+'마디';
  $('leadSummary').textContent=$('liveLead').value+'마디';
  const bpm=Number($('liveStartBpm').value);
  $('bpmSummary').textContent=bpm?String(Number(bpm.toFixed(1))):'—';
}
const sheet=$('liveSheet');
function openPracticePanel(panel){
  for(const section of sheet.querySelectorAll('[data-panel]'))section.hidden=section.dataset.panel!==panel;
  $('liveSheetTitle').textContent={bpm:'BPM',range:'연습 구간',lead:'준비 마디',more:'더 보기'}[panel];
  syncSettings();
  if(!sheet.open)sheet.showModal();
  sheet.scrollTop=0;
}
for(const button of document.querySelectorAll('[data-practice-panel]'))
  button.onclick=()=>openPracticePanel(button.dataset.practicePanel);
for(const button of document.querySelectorAll('[data-percent]'))button.onclick=()=>{
  $('livePercent').value=button.dataset.percent;
  $('livePercent').dispatchEvent(new Event('input'));
};
const cueLabels={early:'▲ 조금 빨라요',late:'▼ 조금 늦어요',ok:'● 잘 맞아요',
  first:'첫 타격을 기다려요',lost:'위치를 찾고 있어요',lead:'준비 박',listen:'악보 듣는 중'};
let cueChangedAt=-Infinity,playBar=null;
function showCue(kind,force=false){
  const cue=$('practiceCue'),strip=cue.parentElement,now=performance.now();
  if(strip.dataset.cue===kind||(!force&&now-cueChangedAt<1000))return;
  cue.textContent=cueLabels[kind];strip.dataset.cue=kind;cueChangedAt=now;
}
function showPlayBar(number,lead){
  const next=lead?null:number;
  if(next===playBar)return;
  playBar=next;
  document.querySelector('.playing-bar')?.classList.remove('playing-bar');
  if(next!=null)$('liveScore').querySelector('[data-bar="'+next+'"]')?.classList.add('playing-bar');
}

function formatTime(value){
  const sec=Math.max(0,Math.floor(value));
  return Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0');
}
function showTime(current,total,measure){
  const seek=$('liveSeek');
  seek.max=total;
  if(!scrubbing)seek.value=current;
  const first=Number($('liveMeasure').value),end=Number($('liveEndMeasure').value);
  const looping=$('liveLoop').checked;
  const loop=looping?' · 반복 '+first+'–'+end:'';
  const lower=mappedFile()?fileBar(first):listening?scoreSeconds(first):Number($('liveOffset').value);
  const upper=mappedFile()?fileBar(end+1):lower+scoreSeconds(end+1)-scoreSeconds(first);
  seek.parentElement.classList.toggle('looping',looping);
  if(looping){
    seek.style.setProperty('--from',Math.min(100,100*lower/total)+'%');
    seek.style.setProperty('--to',Math.min(100,100*upper/total)+'%');
  }
  $('seekLabel').textContent=formatTime(Number(seek.value))+' / '+formatTime(total)+' · '+Math.max(1,measure)+'마디'+loop;
}
// Auto-follow pauses while the viewer scrolls the score themselves (it used to
// snap back every frame, so the score could not be scrolled during playback/loops).
let followPausedUntil=0,autoScrolling=false;
function pauseFollow(){followPausedUntil=performance.now()+4000;}
function wireManualScroll(){
  const pane=document.querySelector('.score-scroll');if(!pane||pane.dataset.manualScroll)return;pane.dataset.manualScroll='1';
  for(const type of ['touchstart','touchmove','wheel'])pane.addEventListener(type,pauseFollow,{passive:true});
  pane.addEventListener('scroll',()=>{if(autoScrolling)autoScrolling=false;else pauseFollow();},{passive:true});
}
function followRow(tick){
  const point=locate(tick), pane=document.querySelector('.score-scroll');
  if(!point||!pane)return;wireManualScroll();
  if(performance.now()<followPausedUntil)return;
  const y=$('liveScore').getBoundingClientRect().top-pane.getBoundingClientRect().top+point.y;
  if(y<0||y+point.h>pane.clientHeight){const before=pane.scrollTop;pane.scrollTop+=y-pane.clientHeight*.25;if(pane.scrollTop!==before)autoScrolling=true;}
}
let renderedScoreWidth=0;
function renderLayout(){
  renderedScoreWidth=$('liveScore').clientWidth;
  const large=$('liveZoom').value==='large';
  renderer.EngravingRules.RenderXMeasuresPerLineAkaSystem=large ? (innerWidth < 500 ? 1 : 2) : (innerWidth < innerHeight ? 2 : 4);
  renderer.Zoom=(innerWidth<500?.72:innerWidth<900?.84:1)*(large?1.24:1);
  // Beside the drum kit the score is narrow: fewer bars per line keep it readable.
  if(!large&&!$('drumKit').hidden&&$('liveScore').clientWidth<640)renderer.EngravingRules.RenderXMeasuresPerLineAkaSystem=2;
  renderer.render();mapScore();mountTargets();
}
function syncTargets(){
  syncSettings();
  const first=Number($('liveMeasure').value),end=Number($('liveEndMeasure').value);
  const enabled=$('liveLoop').checked;
  const locked=uploading||(running&&!listening)||(listening&&!running);
  $('loopToggle').disabled=locked;
  $('loopToggle').setAttribute('aria-pressed',String(enabled));
  $('loopToggle').textContent=enabled?'반복 끄기':'반복 켜기';
  $('loopTools').hidden=locked||!(enabled||selectedRange||pendingEnd);
  $('rangeListen').textContent='🔁 '+first+(end===first?'':'–'+end)+'마디 반복 듣기';
  $('rangeListen').disabled=listening&&enabled;
  if(listening)$('liveLoop').disabled=false;
  if(!listening)$('lapNumber').textContent='';
  $('livePreparation').textContent='준비 '+$('liveLead').value+'마디 → '+first+'마디부터';
  for(const button of document.querySelectorAll('.bar-targets button')){
    const n=Number(button.dataset.bar);
    button.disabled=locked&&!mappedFile();
    button.classList.toggle('selected',(pendingEnd?n===pendingEnd:(enabled||selectedRange)&&n===first));
    button.classList.toggle('in-loop',(enabled||selectedRange)&&n>first&&n<=end);
    button.setAttribute('aria-pressed',String(n===pendingEnd||((enabled||selectedRange)&&n>=first&&n<=end)));
  }
}
function mountTargets(){
  $('liveScore').querySelector('.bar-targets')?.remove();
  const layer=document.createElement('div');layer.className='bar-targets';
  for(const bar of measureGeometry){
    if(bar.lead)continue;
    const button=document.createElement('button');button.type='button';
    button.dataset.bar=bar.number;button.setAttribute('aria-label',bar.number+'마디');
    Object.assign(button.style,{left:bar.left+'px',top:Math.max(0,bar.y-4)+'px',width:Math.max(44,bar.width)+'px',height:Math.max(44,bar.h+8)+'px'});
    let hold,held=false;
    const cancel=()=>clearTimeout(hold);
    button.onpointerdown=()=>{held=false;hold=setTimeout(()=>{held=true;transport(()=>selectBar(bar.number,true));},550);};
    button.onpointerup=button.onpointercancel=button.onpointerleave=cancel;
    button.addEventListener('pointermove',e=>{if(e.pointerType!=='mouse')cancel();},{passive:true});
    button.oncontextmenu=e=>e.preventDefault();
    button.onclick=()=>{if(!held)transport(()=>selectBar(bar.number,false));};
    button.classList.toggle('playing-bar',bar.number===playBar);
    layer.append(button);
  }
  $('liveScore').append(layer);syncTargets();
}
async function selectBar(number,longPress){
  if(mappedFile()){await seekTo(fileBar(number));return;}
  if(uploading||running&&!listening)return;
  const first=Number($('liveMeasure').value);
  if(listening&&!$('liveLoop').checked&&!longPress){
    await seekTo(scoreSeconds(number));return;
  }
  selectedRange=true;
  if(longPress||pendingEnd){
    const anchor=pendingEnd||first;
    $('liveMeasure').value=Math.min(anchor,number);
    $('liveEndMeasure').value=Math.max(anchor,number);
    $('liveLoop').checked=true;pendingEnd=false;
    if(listening){syncTargets();await seekTo(scoreSeconds(Number($('liveMeasure').value)));return;}
    refreshUpcoming?.();
  }else{
    pendingEnd=number;
    if(!listening){
      $('liveMeasure').value=number;
      $('liveEndMeasure').value=number;
      $('liveLoop').checked=false;
    }
  }
  syncTargets();
}
async function togglePause(){
  if(!running||(!listening&&runOptions.microphone))return;
  if(ctx.state==='running'){await ctx.suspend();$('livePause').textContent='계속 재생';}
  else{await ctx.resume();$('livePause').textContent='일시정지';}
}
async function seekTo(seconds){
  if(!running||(!listening&&runOptions.microphone))return;
  const paused=ctx.state==='suspended';
  if(listening){
    const first=Number($('liveMeasure').value),loop=$('liveLoop').checked;
    const end=lastBar();
    const target=Math.max(boundedRange()?scoreSeconds(first):0,Math.min(seconds,scoreSeconds(end+1)-.02));
    if(target<scoreSeconds(first)&&!boundedRange()){
      const scaledBpm=Number($('liveStartBpm').value)*barStarts[0].bpm/barStarts[first-1].bpm;
      $('liveMeasure').value=1;$('liveStartBpm').value=scaledBpm;
    }
    // Restarting re-renders the score, which reset the scroll to the top; keep the view
    // and let auto-follow take over again right away.
    const pane=document.querySelector('.score-scroll'),keep=pane?.scrollTop??0;
    await stopListening();await listen(target,paused);
    if(pane){autoScrolling=true;pane.scrollTop=keep;followPausedUntil=0;}
    return;
  }else{
    const offset=mappedFile()?(boundedRange()?fileBar(runOptions.measure):fileBar(1)):Number($('liveOffset').value);
    const limit=boundedRange()?Math.min(source.buffer.duration,mappedFile()?fileBar(runOptions.end+1):offset+beatPlan.endTime-beatPlan.startTime):source.buffer.duration;
    const target=Math.max(offset,Math.min(seconds,limit-.02));
    if(mappedFile()&&!boundedRange()&&target<fileBar(runOptions.measure))$('liveMeasure').value=1;
    running=false;runToken++;clearInterval(timer);cancelAnimationFrame(frame);clickScheduler.stop();kitView.off();
    source.onended=null;source.stop();node.disconnect();await closeAudio();lapDeadline=Infinity;
    await begin(false,true,target);
  }
  if(paused)await togglePause();
}
function outputGain(control){
  const gain=ctx.createGain();gain.gain.value=Number($(control).value)/100;
  gain.connect(ctx.destination);return gain;
}
function makePlan(measure,end,bpm,startTime,lead,training,mapped=false){
  const first=barStarts[measure-1];
  const bars=barStarts.slice(measure-1,end).map((b,i)=>({length:b.length,bpm:mapped?15*b.length/(fileBar(measure+i+1)-fileBar(measure+i)):b.bpm*bpm/first.bpm}));
  return new BeatPlan({bars,bpm,startTime,leadBars:lead,barBeats:first.length/4,startBar:measure,
    subdivision:Number($('liveSubdivision').value),audible:$('liveMetronome').checked,...training});
}
function prepareAudio(plan,measure,end,play,clickOutput=clickGain,noteOutput,lap){
  const clicks=new ClickScheduler(ctx,plan,time=>node?.port.postMessage({type:'click',time}),clickOutput);
  const last=barStarts[end-1];
  const traced=play&&((hit,time)=>{const log=window.liveTelemetry.scoreNotes;if(log&&log.length<4000)log.push({time,lap,tick:hit.grid_tick+(hit.subtick??0)/2});return play(hit,time,noteOutput);});
  const pump=play?scoreSchedule(scoreData.events,plan,barStarts[measure-1].tick,last.tick+last.length,traced):null;
  return {plan,clicks,pump};
}
function soundPlan(measure,end,play){
  const audio=prepareAudio(beatPlan,measure,end,play);
  clickScheduler=audio.clicks;scorePump=audio.pump;
}
function wireAudioControls(){
$('scoreVolume').oninput=()=>{if(scoreGain)scoreGain.gain.value=Number($('scoreVolume').value)/100;};
$('clickVolume').oninput=()=>{if(clickGain)clickGain.gain.value=Number($('clickVolume').value)/100;};
$('headphones').onchange=()=>{
  $('monitorScore').disabled=!$('headphones').checked;
  if(!$('headphones').checked){$('monitorScore').checked=false;$('monitorWarning').hidden=true;}
};
$('monitorScore').onchange=()=>{$('monitorWarning').hidden=!$('monitorScore').checked;};
}
let runOptions,cycle=0,cycleReports=[];
let completedTake=null,originalSettings=null,nextResultStart=null;
let displayBase=0,displayLeadTicks=0,measureGeometry=[];
let reference,scoreData,xmlDocument,renderer,geometry=[],barStarts=[],selectedFile,ctx,source,node,mute,micStream,inputFile;
let running=false,follower,runToken=0,frame,timer,startAt=0,uploading=false;
let markRevision=-1,pendingPaint=[],visibleNotes=new Map(),lastLost=false;
const calibrationGroup=$('calibrationGroup');
const calibration=attachCalibration(sheet,()=>running||transition);
calibrationGroup.append(sheet.querySelector('.sheet-body > fieldset'));
let captureRun,wakeSession,lastRecordingUrl;
let finishing=false;
const referenceKey='drumscribe.practiceReference';
const stored=key=>{try{return localStorage.getItem(key);}catch{return null;}};
function rememberReference(id){
  try{if(id)localStorage.setItem(referenceKey,id);else localStorage.removeItem(referenceKey);}catch{}
}
function releaseWake(){
  const session=wakeSession;
  wakeSession=null;
  void session?.lock?.release().catch(()=>{});
}
async function keepAwake(){
  if(document.hidden||!navigator.wakeLock?.request)return;
  if(wakeSession&&(wakeSession.pending||!wakeSession.lock.released))return;
  const session={pending:true};
  wakeSession=session;
  try{
    const lock=await navigator.wakeLock.request('screen');
    if(wakeSession!==session)await lock.release();
    else {session.lock=lock;session.pending=false;}
  }catch{if(wakeSession===session)wakeSession=null;}
}
async function closeAudio(){
  const audio=ctx;
  ctx=null;
  captureRun=null;
  releaseWake();
  if(!calibration.busy)forPlayback();
  if(audio&&audio.state!=='closed')await audio.close();
}
async function startRecorder(run){
  const signal=run.events.signal;
  signal.throwIfAborted();
  const recorder=new MediaRecorder(micStream),chunks=[];
  run.recorder=recorder;
  recorder.ondataavailable=event=>{if(event.data.size)chunks.push(event.data);};
  run.done=new Promise(resolve=>{
    recorder.onstop=()=>{
      const type=recorder.mimeType;
      resolve(new File(chunks,`practice.${type.includes('mp4')?'m4a':'webm'}`,{type}));
    };
  });
  await new Promise((resolve,reject)=>{
    const listeners=new AbortController(),options={signal:listeners.signal};
    const settle=error=>{
      clearTimeout(deadline);
      listeners.abort();
      signal.removeEventListener('abort',abort);
      if(error)reject(error);else resolve();
    };
    const abort=()=>settle(signal.reason);
    const deadline=setTimeout(()=>settle(new Error('녹음을 시작하지 못했어요. 마이크를 확인하고 다시 시도해 주세요.')),3000);
    signal.addEventListener('abort',abort,{once:true});
    recorder.addEventListener('start',()=>{
      if(micStream.getAudioTracks().some(track=>track.readyState==='ended')){
        interrupted('녹음 전에 마이크 연결이 끊겼어요. 다시 연결해 주세요.');
        return;
      }
      run.recordedAt=performance.now();
      settle();
    },options);
    recorder.addEventListener('error',event=>settle(event.error||new Error('녹음을 시작하지 못했어요.')),options);
    recorder.addEventListener('stop',()=>settle(new Error('녹음 전에 마이크 연결이 끊겼어요. 다시 연결해 주세요.')),options);
    try{recorder.start();}catch(error){settle(error);}
  });
}
async function stopRecorder(save){
  const run=captureRun,recorder=run?.recorder;
  if(!recorder)return;
  let timeout;
  try{
    if(recorder.state!=='inactive'){
      try{recorder.stop();}catch{/* The recorder or its track may already have stopped. */}
    }
    // An attempt with no start event may never emit stop either.
    if(run.recordedAt==null)return;
    const file=await Promise.race([run.done,new Promise(resolve=>{timeout=setTimeout(()=>resolve(null),3000);})]);
    inputFile=file;
    if(save)offerRecording(file);
  }finally{
    clearTimeout(timeout);
    recorder.ondataavailable=null;
    recorder.onstop=null;
  }
}
async function stopCapture(save){
  captureRun?.events.abort();
  try{await stopRecorder(save);}
  finally{
    micStream?.getTracks().forEach(track=>track.stop());
    micStream=null;
  }
}
function resetRecording(){
  if(lastRecordingUrl)URL.revokeObjectURL(lastRecordingUrl);
  lastRecordingUrl=null;$('practiceSave').hidden=true;$('practiceSave').removeAttribute('href');
  $('practiceEnded').textContent='';
}
function offerRecording(file){
  if(!file?.size)return;
  const link=$('practiceSave');
  if(lastRecordingUrl)URL.revokeObjectURL(lastRecordingUrl);
  lastRecordingUrl=URL.createObjectURL(file);
  link.href=lastRecordingUrl;link.download=file.name;link.hidden=false;
}
function interrupted(reason){
  if(!captureRun||captureRun.reason||finishing)return;
  captureRun.reason=reason;
  if(running){
    $('practiceEnded').textContent=reason;
    void action(()=>finish(false));
  }else captureRun.events.abort(new Error(reason));
}
function watchCapture(){
  const events=new AbortController(),options={signal:events.signal};
  captureRun={events};
  const lostMic=()=>interrupted(captureRun.recordedAt==null?
    '녹음 전에 마이크 연결이 끊겼어요. 다시 연결해 주세요.':'마이크가 끊겨서 여기까지 녹음했어요.');
  const tracks=micStream.getAudioTracks();
  for(const track of tracks)track.addEventListener('ended',lostMic,options);
  const audio=ctx;
  audio.addEventListener('statechange',()=>{if(running&&audio.state!=='running')lostMic();},options);
  if(document.hidden)noteHiddenCapture();
  else if(!tracks.length||tracks.some(track=>track.readyState==='ended'))lostMic();
}
function noteHiddenCapture(){
  interrupted(captureRun?.recordedAt==null?
    '화면이 가려져서 녹음을 시작하지 못했어요. 다시 시도해 주세요.':'화면이 꺼져서 여기까지 녹음했어요.');
}
document.addEventListener('visibilitychange',()=>{
  if(document.hidden)noteHiddenCapture();
  else if(running)void keepAwake();
});
// Explicit telemetry for headless latency measurement; no server round-trip.
window.liveTelemetry={paintEvents:[],onsets:[],audioStarted:null,finished:false,scoreNotes:[],cursorSamples:[]};
async function request(url,options){const r=await fetch(url,options),data=await r.json();if(!r.ok)throw new Error(typeof data.detail==='string'?data.detail:'입력값을 확인해 주세요');return data;}
function fileSupported(){return isSecureContext&&!!window.AudioWorkletNode;}
function microphoneIssue(){
  if(!isSecureContext)return '아이폰에서 마이크를 쓰려면 https로 열린 주소가 필요해요.';
  if(!navigator.mediaDevices?.getUserMedia)return '이 브라우저에서는 마이크를 사용할 수 없어요.';
  if(!window.AudioWorkletNode)return '소리 분석을 지원하는 Safari 또는 Chrome에서 열어 주세요.';
  return '';
}
function error(e){
  const denied=e.name==='NotAllowedError';
  $('liveError').textContent=denied?'Safari에서는 주소 막대의 페이지 메뉴 → 웹 사이트 설정 → 마이크에서 허용을 선택해 주세요.':e.message||String(e);
  $('micRecovery').hidden=!denied&&e.name!=='SecurityError';
  $('micRetry').hidden=!denied;
  $('recoveryFile').hidden=!fileSupported();
  $('liveError').hidden=false;
}
async function action(fn){try{$('liveError').hidden=true;$('micRecovery').hidden=true;await fn();}catch(e){error(e);}}
let scoreFocus=false;
const shortLandscape=matchMedia('(orientation: landscape) and (min-width: 760px) and (max-height: 480px)');
try{scoreFocus=localStorage.getItem('drumscribe.scoreFocus')==='1';}catch{}
function syncCompact(){
  const active=document.body.classList.contains('active-session');
  const compact=active||shortLandscape.matches?$('liveZoom').value==='large':scoreFocus;
  document.body.classList.toggle('compact',compact);
  const b=$('scoreFocus');if(!b)return;
  b.setAttribute('aria-pressed',String(compact));
  b.setAttribute('aria-label',compact?'원래 화면으로':'악보 크게 보기');b.title=b.getAttribute('aria-label');
}
shortLandscape.addEventListener('change',syncCompact);
function busy(value,active=value&&!uploading){
  document.body.classList.toggle('active-session',active);
  syncCompact();
  $('liveReference').disabled=value && !uploading;
  syncKit();
  $('listenOptions').hidden=!listening;
  $('liveStop').textContent=listening?'듣기 끝내기':'끝내고 결과 보기';
  $('quickPlay').hidden=running;
  $('quickPlay').disabled=value;
  $('kitKind').disabled=value;
  document.querySelector('.timeline').hidden=!running||(!listening&&runOptions?.microphone);
  $('loopToggle').disabled=value&&!listening;
  if(value&&!listening)$('loopTools').hidden=true;
  const lockedControls=['liveListen','headphones','liveMeasure','liveStartMode','liveStartBpm',
    'livePercent','liveLead','liveSubdivision','liveSoundBars','liveSilentBars','liveLoop',
    'liveEndMeasure','liveLoopPercent','liveStepBpm','livePassRatio','liveOffset','liveFile','liveMic','liveReload'];
  for(const id of lockedControls)$(id).disabled=value;
  if(value)$('liveDelete').disabled=true;
  else syncDelete();
  $('monitorScore').disabled=value||!$('headphones').checked;
  $('alignAgain').disabled=value||!selectedFile||!!alignmentRequest;
  $('livePlay').disabled=value;
  $('liveStop').disabled=!running;
  if(!value&&reference&&renderer&&renderedScoreWidth!==$('liveScore').clientWidth){
    renderLayout();
    drawMarks();
  }
}
async function references(){
  const rows=await request('/api/practice-scores');
  const asked=new URLSearchParams(location.search).get('job'),wanted=asked??stored(referenceKey);
  $('liveReference').replaceChildren(new Option('기준 악보를 골라 주세요',''),...rows.map(r=>new Option(`${r.kind} · ${r.title}`,r.id)));
  practiceRows=new Map(rows.map(r=>[r.id,r]));syncDelete();
  $('emptyHint').textContent='';
  // An address opens exactly its version; the remembered score opens as its latest one.
  let known=rows.some(r=>r.id===wanted)||asked&&await knownReference(asked)?wanted:null;
  if(!known&&!asked&&wanted){const old=await request(`/api/jobs/${wanted}`).catch(()=>null);known=rows.find(r=>r.score_id&&r.score_id===old?.score_id)?.id;}
  if(known){$('liveReference').value=known;syncDelete();await loadReference(known);}
  else {
    await loadReference('');
    if(!rows.length)$('emptyHint').innerHTML='<strong>연습할 악보가 없어요</strong><a class="btn primary" href="/scores.html">PDF 가져오기</a><a class="btn" href="/">녹음으로 악보 만들기</a>';
  }
}
// The list shows each score once. An older version is added only when an address or a record asks for it.
async function knownReference(id){
  if(!id)return false;
  if(practiceRows.has(id))return true;
  if(!roundId.test(id))return false;
  let job;
  try{job=await request(`/api/jobs/${id}`);}catch{return false;}
  if(job.status!=='done')return false;
  const latest=[...practiceRows.values()].find(r=>r.score_id&&r.score_id===job.score_id),made=new Date(job.created_at);
  const when=isNaN(made)?'':` ${made.getMonth()+1}월 ${made.getDate()}일 ${String(made.getHours()).padStart(2,'0')}:${String(made.getMinutes()).padStart(2,'0')}`;
  const row={id,kind:job.source_type==='pdf'?'PDF 악보':'앱이 만든 악보',title:`${latest?.title??job.title}${job.score_id?` · 이전 버전${when}`:''}`,score_id:job.score_id,versions:latest?.versions,name:latest?.title??job.title};
  practiceRows.set(id,row);
  $('liveReference').append(new Option(`${row.kind} · ${row.title}`,id));
  return true;
}
let referenceRevision=0;
async function loadReference(id){
  const revision=++referenceRevision;
  const row=practiceRows.get(id);
  const picker=$('liveReference');
  picker.title=picker.selectedOptions[0]?.textContent || '';
  const caption=document.querySelector('.reference-caption');
  caption.hidden=!row;
  caption.querySelector('.reference-kind').textContent=row?.kind||'';
  document.querySelector('.reference-picker label').textContent=row?'악보 바꾸기':'악보 고르기';
  picker.setAttribute('aria-label',row?'악보 바꾸기':'악보 고르기');
  caption.querySelector('.reference-name').textContent=row?.title || '';
  if(uploading){
    uploading=false;
    $('liveDetailStatus').textContent='';
    busy(false);
  }
  reference=null;
  kitView.off();syncKit();
  $('liveControls').disabled=true;
  resetAlignment();
  if(!id){rememberReference(null);if(!outcome)history.replaceState({},'', '/live.html');reference=null;xmlDocument=null;barStarts=[];renderer=null;$('liveScore').replaceChildren();return;}
  const url=`/api/jobs/${id}`;
  const [job,events,r]=await Promise.all([request(url),request(url+'/events.json'),fetch(url+'/score.musicxml')]);
  if(!r.ok)throw new Error('기준 악보를 불러오지 못했어요');
  const xml=await r.text();
  if(revision!==referenceRevision)return;
  reference=job;scoreData=events;
  caption.querySelector('.reference-name').title=row?.title||'';
  kitView.load(scoreData.events);syncKit();
  xmlDocument=new DOMParser().parseFromString(xml,'application/xml');for(const words of xmlDocument.querySelectorAll('direction words'))words.closest('direction').remove();
  if(!renderer)renderer=new opensheetmusicdisplay.OpenSheetMusicDisplay($('liveScore'),{autoResize:false,backend:'svg',drawTitle:false,drawPartNames:false,drawComposer:false,followCursor:false,newSystemFromXML:false,drawMetronomeMarks:false});
  renderer.EngravingRules.AutoGenerateMultipleRestMeasuresFromRestMeasures=false;
  pendingEnd=false;selectedRange=false;$('liveLoop').checked=false;$('rangeMode').value='whole';
  let sum=0,beats=4,beatType=4;barStarts=[...xmlDocument.querySelectorAll('part > measure')].map((m,i)=>{beats=Number(m.querySelector('attributes time beats')?.textContent)||beats;beatType=Number(m.querySelector('attributes time beat-type')?.textContent)||beatType;const timing=scoreData.notation.bars?.[i];const entry={tick:sum,length:timing?.ticks??beats*16/beatType,bpm:timing?.bpm??scoreData.notation.bpm};sum+=entry.length;return entry;});
  caption.querySelector('.reference-kind').textContent=(row?.kind||'')+' · '+barStarts.length+'마디';
  scoreDuration=0;for(const bar of barStarts){bar.seconds=scoreDuration;scoreDuration+=bar.length*15/bar.bpm;}
  $('liveMeasure').value=1;$('liveStartBpm').value=scoreData.notation.bpm;$('livePercent').value=100;$('liveMeasure').max=barStarts.length;$('liveEndMeasure').max=barStarts.length;$('liveEndMeasure').value=barStarts.length;$('liveScoreBpm').textContent=Number(scoreData.notation.bpm.toFixed(1));
  $('liveBpm').textContent=scoreData.notation.bpm.toFixed(1);$('livePosition').textContent='시작할 준비가 됐어요';$('liveFinal').hidden=true;
  $('liveRecovery').textContent='';
  visibleNotes.clear();await preview();
  if(revision===referenceRevision){$('liveControls').disabled=false;rememberReference(id);if(!outcome)history.replaceState({},'',`/live.html?job=${id}`);syncSettings();matchFile();}
}
function mapScore(){
  geometry=[];const box=$('liveScore').getBoundingClientRect(),cursor=renderer.cursor;
  cursor.show();cursor.reset();for(let guard=0;guard<40000&&!cursor.iterator.EndReached;guard++){
    const r=cursor.cursorElement.getBoundingClientRect();let els=[];try{els=(cursor.GNotesUnderCursor()||[]).filter(n=>!n.sourceNote?.isRest?.()).map(n=>n.getSVGGElement?.()).filter(Boolean);}catch{}geometry.push({tick:cursor.iterator.currentTimeStamp.RealValue*16,x:r.left-box.left+r.width/2,y:r.top-box.top,h:r.height,els});cursor.next();
  }cursor.hide();
  measureGeometry=[];const baseIndex=barStarts.findIndex(b=>b.tick===displayBase),baseBar=barStarts[baseIndex];
  if(baseBar){const leads=Math.round(displayLeadTicks/baseBar.length);
    for(const [i,staves] of renderer.GraphicSheet.MeasureList.entries()){
      const m=staves[0],s=m?.stave,b=i<leads?{tick:i*baseBar.length,length:baseBar.length}:barStarts[baseIndex+i-leads];if(!s||!b)continue;
      const tick=i<leads?b.tick:displayLeadTicks+b.tick-displayBase,point=geometry.find(p=>p.tick>=tick-1e-6&&p.tick<tick+b.length-1e-6);if(!point)continue;
      const zoom=renderer.Zoom||1,svg=m.svgGElement?.ownerSVGElement,offset=(svg?.getBoundingClientRect().left??box.left)-box.left;
      measureGeometry.push({number:baseIndex+i-leads+1,left:s.x*zoom+offset,width:s.width*zoom,tick,length:b.length,x:(s.getNoteStartX?.()??s.x+12)*zoom+offset,right:(s.getNoteEndX?.()??s.x+s.width-6)*zoom+offset,y:point.y,h:point.h,empty:m.hasOnlyRests,lead:i<leads});
    }
  }
}
// Drum kit picture: what the score says to hit at the position the bar is on.
const kitHost=$('drumKit'),kitView=createKitView($('kitArt'));
const kitPreference=stored('drumscribe.kit');
let kitOn=kitPreference===null?Math.min(innerWidth,innerHeight)>=600:kitPreference!=='0';
function syncKit(){
  const shown=kitOn&&!!reference;
  document.body.classList.toggle('has-reference',!!reference);
  $('kitToggle').hidden=!reference;
  $('kitToggle').setAttribute('aria-pressed',String(kitOn));
  kitHost.hidden=!shown;
  document.body.classList.toggle('with-kit',shown);
  const toggle=$('kitToggle');
  const home=document.body.classList.contains('active-session')?document.querySelector('.practice-finish'):$('emptyHint').parentNode;
  if(toggle.parentNode!==home){const focused=document.activeElement===toggle;home.append(toggle);if(focused)toggle.focus();}
  $('scoreFocus').hidden=!reference;
}
function driveKit(tick,secondsPerTick,first,last){
  if(!kitHost.hidden)kitView.update(tick,secondsPerTick,barStarts[first-1].tick,barStarts[last-1].tick+barStarts[last-1].length);
}
async function preview(practice=false,retainMarks=false){
  if(!xmlDocument||running)return;
  const selected=Number($('liveMeasure').value),measure=practice?selected:1;
  const lead=practice||(listening&&selected===1)?Number($('liveLead').value):0;
  if(!Number.isInteger(measure)||!barStarts[measure-1]||!Number.isInteger(lead)||lead<0||lead>4)return;
  const doc=xmlDocument.cloneNode(true),part=doc.querySelector('part'),all=[...part.children];
  const attrs=all.slice(0,measure).reverse().find(m=>m.querySelector('attributes'))?.querySelector('attributes')?.cloneNode(true),divisions=Number(attrs?.querySelector('divisions')?.textContent)||4;
  all.slice(0,measure-1).forEach(m=>m.remove());
  if(practice&&boundedRange())all.slice(lastBar()).forEach(m=>m.remove());
  const first=part.querySelector('measure');
  if(attrs){first.querySelector('attributes')?.remove();first.prepend(attrs.cloneNode(true));}
  const bar=barStarts[measure-1];
  for(let i=0;i<lead;i++){
    const m=doc.createElement('measure');m.setAttribute('number',String(i-lead));
    if(i===0&&attrs)m.append(attrs.cloneNode(true));
    const n=doc.createElement('note'),r=doc.createElement('rest'),d=doc.createElement('duration');r.setAttribute('measure','yes');d.textContent=bar.length/4*divisions;
    n.append(r,d);m.append(n);part.insertBefore(m,first);
  }
  displayBase=bar.tick;displayLeadTicks=lead*bar.length;
  await renderer.load(doc);renderLayout();if(!retainMarks)visibleNotes.clear();drawMarks();
}
function locate(tick){
  tick=tick-displayBase+displayLeadTicks;
  const bar=measureGeometry.findLast(b=>b.tick<=tick+1e-6);
  if(bar&&(bar.lead||bar.empty))return {...bar,x:bar.x+(bar.right-bar.x)*Math.max(0,Math.min(1,(tick-bar.tick)/bar.length))};
  if(!geometry.length)return null;let low=0,high=geometry.length-1;while(low<high){const mid=(low+high+1)>>1;if(geometry[mid].tick<=tick+1e-6)low=mid;else high=mid-1;}
  const here=geometry[low],next=geometry[low+1];let x=here.x;if(next&&here.y===next.y&&next.tick>here.tick)x+=(next.x-here.x)*Math.max(0,Math.min(1,(tick-here.tick)/(next.tick-here.tick)));
  else if(bar&&here.tick<bar.tick+bar.length)x+=(bar.right-here.x)*Math.max(0,Math.min(1,(tick-here.tick)/(bar.tick+bar.length-here.tick)));
  return {...here,x};
}
// Results use the same ▲ early and ▼ late as the measure map; live marks keep their arrows.
function resultShape(status,x,y){
  const down=status==='late';
  return `<path class="m-${status}" d="M${x-3.8} ${y+(down?-3.2:3.2)}H${x+3.8}L${x} ${y+(down?3.6:-3.6)}Z"/>`;
}
function shape(status,x,y){if(outcome&&(status==='early'||status==='late'))return resultShape(status,x,y);if(status==='ok')return `<circle class="m-ok" cx="${x}" cy="${y}" r="2.6"/>`;if(status==='missed')return `<circle class="m-missed" cx="${x}" cy="${y}" r="3"/>`;return `<path class="m-${status}" d="${status==='early'?`M${x+3} ${y-3.6}L${x-3.8} ${y}L${x+3} ${y+3.6}Z`:`M${x-3} ${y-3.6}L${x+3.8} ${y}L${x-3} ${y+3.6}Z`}"/>`;}
function drawMarks(tick=null){
  let svg=$('liveMarks');if(!svg){svg=document.createElementNS(NS,'svg');svg.id='liveMarks';svg.classList.add('marks');$('liveScore').append(svg);}
  svg.setAttribute('width',$('liveScore').clientWidth);svg.setAttribute('height',$('liveScore').clientHeight);let parts=[];
  for(const n of visibleNotes.values()){const p=locate(n.grid_tick);if(!p)continue;const row=['cymbal','snare','kick'].indexOf(family(n.instrument)),y=p.y+p.h+36+row*9;
    parts.push(`<g data-note="${n.index}">${shape(n.status,p.x,y)}<title>${n.status==='ok'?'맞음':n.status==='early'?'빠름':n.status==='late'?'늦음':'안 침'} ${n.offset_ms==null?'':Math.round(n.offset_ms)+'ms'}</title></g>`);}
  if(outcome?.state?.result&&!outcome.changed&&$('practiceOutcome').classList.contains('details-open')){
    for(const hit of outcome.state.result.extras??[]){
      if(hit.tick<0)continue;
      const position=locate(hit.tick);
      if(!position)continue;
      const {x}=position,y=position.y+position.h+48;
      parts.push(`<path class="m-extra" d="M${x-2.6} ${y-2.6}l5.2 5.2M${x+2.6} ${y-2.6}l-5.2 5.2"><title>더 침</title></path>`);
    }
  }
  for(const [kind,at] of (listening?[['reference',referenceTick]]:[['reference',referenceTick],['performance',performanceTick]])){const p=tick==null?null:locate(at);if(p)parts.push(`<path class="live-current live-${kind}" d="M${p.x} ${p.y}v${p.h}"/>`);}svg.innerHTML=parts.join('');
}
function accept(notes){for(const n of notes){visibleNotes.set(n.index,n);if(n.played_time!=null)pendingPaint.push(n);}}
// Set before the count itself, so the dots change in the same frame as the bar.
function showBeats(count,plan){
  const beats=count.lead||!barStarts[count.measure-1]?plan.barBeats:barStarts[count.measure-1].length/4;
  document.querySelector('.count').dataset.beats=Math.max(1,Math.ceil(beats-1e-9));
}
function paint(){
  if(!running)return;const now=ctx.currentTime;beatClock.followPlan(beatPlan,now);accept(follower.advance(now));const state=follower.snapshot(now);const timing=beatClock.snapshot(now);referenceTick=follower.baseTick+timing.targetBeat*4;performanceTick=follower.baseTick+timing.beat*4;
  if(mappedFile()){
    const heard=heardNow(ctx),segment=beatPlan.segments.findLast(s=>s.time<=heard)??beatPlan.segments[0];
    performanceTick=referenceTick=barStarts[runOptions.measure-1].tick+segment.beat*4+(heard-segment.time)*segment.bpm/15;
    highlightNotes(referenceTick);
    if(window.liveTelemetry.cursorSamples.length<40000)window.liveTelemetry.cursorSamples.push({ctxTime:heard,tick:referenceTick});
  }
  const playing=beatPlan.segments.findLast(s=>s.time<=now)??beatPlan.segments[0];
  driveKit(referenceTick,15/playing.bpm,runOptions.measure,runOptions.end);
  $('liveGap').textContent=`${Math.abs(timing.gapBeats).toFixed(2)}박 · ${Math.abs(timing.gapMs).toFixed(0)}ms ${timing.gapMs<0?'빠름':'늦음'}`;$('liveGap').dataset.direction=timing.gapMs<0?'early':'late';
  const count=beatPlan.now(Math.max(now,beatPlan.at(beatPlan.first).time));showBeats(count,beatPlan);$('liveCount').textContent=count.label;$('liveCountBar').textContent=count.lead?`준비 ${count.bar+beatPlan.leadBars+1}마디`:`${count.measure}마디`;
  $('liveBpm').textContent=displayTempo.value.toFixed(1);$('livePosition').dataset.lost=String(timing.lost);
  const scoreBpm=Number($('liveScoreBpm').textContent)||120;
  const tolerance=Math.min(40,.18*15000/scoreBpm);
  const timingCue=Math.round(Math.abs(timing.gapMs))<=tolerance?'ok':timing.gapMs<0?'early':'late';
  showCue(count.lead?'lead':!beatClock.hits.length?'first':timing.lost?'lost':timingCue);
  showPlayBar(count.measure,count.lead);
  if(state.started)$('liveStatus').textContent='박자 위주의 빠른 표시 · 연주를 따라가고 있습니다';
  if(state.lost!==lastLost){window.liveTelemetry.trackerEvents.push({time:now,tick:state.tick,lost:state.lost});lastLost=state.lost;}
  if(state.lastResync){const resumed=state.lastResync;$('liveRecovery').textContent=`${Math.floor(resumed.tick/16)+1}마디에 다시 붙었어요 · 시작 후 ${Math.max(0,resumed.time-startAt).toFixed(1)}초`;}
  const bar=Math.max(0,barStarts.findLastIndex(b=>b.tick<=state.tick));$('livePosition').textContent=state.lost?'위치를 잃었어요':!state.started?'첫 타격을 기다리고 있어요':`${bar+1}마디 · ${((state.bpm/state.scoreBpm-1)*100).toFixed(1)}%`;
  if(markRevision!==state.revision){drawMarks(mappedFile()?referenceTick:state.started?state.tick:null);markRevision=state.revision;}
  else {for(const [kind,tick] of [['reference',referenceTick],['performance',performanceTick]]){const p=locate(tick),cursor=$('liveMarks')?.querySelector('.live-'+kind);if(p&&cursor)cursor.setAttribute('d',`M${p.x} ${p.y}v${p.h}`);}}
  if(pendingPaint.length){const drawn=pendingPaint;pendingPaint=[];requestAnimationFrame(()=>{const paintedAt=ctx?.currentTime??now;for(const note of drawn)window.liveTelemetry.paintEvents.push({index:note.index,onsetTime:note.played_time,paintedAt,status:note.status,expectedTime:note.expected_time});});}
  followRow(performanceTick);
  if(!runOptions.microphone) showTime(fileStart+Math.max(0,now-fileAt),source.buffer.duration,count.measure);
  frame=requestAnimationFrame(paint);
}
function scheduleClicks(){if(!running||ctx.state==='suspended')return;
  if(!listening&&ctx.currentTime>=lapDeadline){lapDeadline=Infinity;action(()=>finish(!runOptions.loop,runOptions.loop));return;}beatPlan.audible=$('liveMetronome').checked;clickScheduler.pump();scorePump?.(ctx.currentTime);}
async function begin(microphone,continuation=false,seek=null){
  if(running||uploading||finishing)return;
  try{await beginRun(microphone,continuation,seek);}
  catch(e){
    const reason=captureRun?.reason;
    if(running)await finish(false);
    else {
      try{await stopCapture(!!reason);}
      finally{
        try{await closeAudio();}
        finally{busy(false);}
      }
    }
    throw reason?new Error(reason):e;
  }
}
async function beginRun(microphone,continuation,seek){
  if(running||uploading)return;if(calibration.busy)throw new Error('지연 보정이 끝난 뒤 시작해 주세요.');if(!reference)throw new Error('기준 악보를 골라 주세요');
  if(!continuation&&seek===null)playbackAlignment=microphone?null:alignment;
  const resultStart=nextResultStart;
  if(!continuation&&seek===null){
    cycle=0;cycleReports=[];completedTake=null;
    if(!resultStart&&$('liveLoop').checked&&(microphone||(!playbackAlignment&&!manualFile))){
      $('liveStartBpm').value=(scoreData.notation.bpm*Number($('liveLoopPercent').value)/100).toFixed(1);
      $('livePercent').value=$('liveLoopPercent').value;
    }
  }
  const measure=Number($('liveMeasure').value),mapped=!microphone&&playbackAlignment;
  const bpm=mapped?15*barStarts[measure-1].length/(fileBar(measure+1)-fileBar(measure)):Number($('liveStartBpm').value);
  const offset=mapped?fileBar(measure):Number($('liveOffset').value);
  if(!Number.isInteger(measure)||measure<1||measure>barStarts.length||!Number.isFinite(bpm)||bpm<20||bpm>400||!Number.isFinite(offset)||offset<0)throw new Error('시작 마디·BPM·파일 위치를 확인해 주세요');
  if(microphone&&microphoneIssue())throw new DOMException(microphoneIssue(),'SecurityError');
  if(!microphone&&!selectedFile)throw new Error('녹음 파일을 골라 주세요');
  if(!isSecureContext)throw new Error(`이 주소(${location.host})는 보안 연결(https)이 아니라서 브라우저가 소리 분석을 막아요. https로 시작하는 주소로 열어 주세요.`);
  if(!window.AudioWorkletNode)throw new Error('이 브라우저는 소리 분석 기능을 지원하지 않아요. 최신 Safari나 Chrome에서 열어 주세요.');
  const training=trainingOptions($('liveSoundBars').value,$('liveSilentBars').value),end=lastBar(),loop=$('liveLoop').checked,once=boundedRange()&&!loop;
  if(!Number.isInteger(end)||end<measure||end>barStarts.length)throw new Error('끝 마디를 시작 마디 이후로 골라 주세요');
  const step=Number($('liveStepBpm').value),pass=Number($('livePassRatio').value)/100,percent=Number($('liveLoopPercent').value);
  if(!Number.isFinite(step)||step<0||step>40||!Number.isFinite(pass)||pass<0||pass>1||!Number.isFinite(percent)||percent<50||percent>120)throw new Error('반복 빠르기·통과 기준을 확인해 주세요');
  const lead=Number($('liveLead').value);
  if(!Number.isInteger(lead)||lead<0||lead>4)throw new Error('준비 마디는 0~4개로 골라 주세요');
  if(!continuation&&seek===null){
    originalSettings=resultStart?.original??{start:measure,end,bpm,lead,loop,mode:microphone?'mic':'file'};
  }
  runOptions={loop,microphone,measure,end,step,pass};
  const detailOptions={start_bar:measure,end_bar:end,revision:reference.revision};
  runOptions.detail=detailOptions;
  if(!microphone&&(mapped||manualFile))Object.assign(detailOptions,{start_seconds:offset,start_bpm:bpm});
  await openAudio(microphone);await ctx.audioWorklet.addModule('/live-worklet.mjs?v=round-b1');
  node=new AudioWorkletNode(ctx,'drum-onsets');mute=ctx.createGain();mute.gain.value=0;node.connect(mute).connect(ctx.destination);
  inputFile=selectedFile;runToken++;const token=runToken;lastLost=false;$('liveRecovery').textContent='';window.liveTelemetry={paintEvents:[],onsets:[],trackerEvents:[],audioStarted:null,finished:false,sampleRate:ctx.sampleRate};
  if(microphone){
    micStream=await navigator.mediaDevices.getUserMedia(calibration.constraints());
    watchCapture();
    captureRun.events.signal.throwIfAborted();
    source=ctx.createMediaStreamSource(micStream);
    await calibration.configure(node,micStream,ctx);
    await startRecorder(captureRun);
  }else{
    const decoded=decodedFile??=await ctx.decodeAudioData(await selectedFile.arrayBuffer());if(offset>=decoded.duration)throw new Error('파일 시작 위치가 녹음 길이를 벗어났어요');source=ctx.createBufferSource();source.buffer=decoded;
  }
  await preview(!(mapped&&!boundedRange()&&measure>1));
  clickGain=outputGain('clickVolume');scoreGain=outputGain('scoreVolume');
  const play=$('monitorScore').checked&&$('headphones').checked?await makeKit():null;
  // Anchor the count-in after Safari has resumed the microphone's audio clock.
  await resumeAudio(ctx,captureRun?.events.signal);
  const count=true,countSeconds=seek===null?lead*barStarts[measure-1].length/4*60/bpm:0;
  const clockNow=ctx.currentTime;
  fileAt=clockNow+.2+countSeconds;
  fileStart=seek??offset;
  startAt=fileAt-(fileStart-offset);
  // The recorder can keep capturing while the AudioContext clock is suspended.
  if(microphone)Object.assign(detailOptions,{
    start_seconds:(performance.now()-captureRun.recordedAt)/1000+startAt-clockNow,start_bpm:bpm
  });
  beatPlan=makePlan(measure,runOptions.end,bpm,startAt,lead,training,mapped);
  soundPlan(measure,runOptions.end,play);
  const endTick=barStarts[runOptions.end-1].tick+barStarts[runOptions.end-1].length;
  const segment=beatPlan.segments.findLast(s=>s.time<=fileAt)??beatPlan.segments[0];
  const firstTick=barStarts[measure-1].tick;
  const seekTick=seek===null?firstTick:firstTick+segment.beat*4+(fileAt-segment.time)*segment.bpm/15;
  beatClock=new BeatClock({bpm,startTime:startAt,subdivision:4,barBeats:barStarts[measure-1].length/4,mode:'local'});
  follower=new FlowFollower(scoreData.events.filter(e=>e.grid_tick+(e.subtick??0)/2>=seekTick-1e-6&&e.grid_tick<endTick),scoreData.notation.bpm,{clock:beatClock,startTick:barStarts[measure-1].tick,startTime:count?startAt:null,barTicks:barStarts[measure-1].length});
  // A user-entered count-in BPM is the initial player tempo; score BPM stays
  // separate in the large readout and tolerance follows the player's clock.
  follower.tickSeconds=15/bpm;if(count)follower.offset=startAt-follower.baseTick*follower.tickSeconds;
  if(seek!==null){
    beatClock.targetBpm=segment.bpm;beatClock.seconds=60/segment.bpm;
    beatClock.origin=segment.time-segment.beat*beatClock.seconds;
    beatClock.targetOrigin=beatClock.origin;beatClock.planSegment=segment;
  }
  displayTempo=new DisplayTempo(60/beatClock.seconds,seek===null?startAt:fileAt,beatClock.barBeats);
  node.port.onmessage=e=>{if(token!==runToken||!running||e.data.type!=='onsets')return;for(const onset of e.data.events)if(onset.time>=startAt-.050){
    beatClock.followPlan(beatPlan,onset.time);
    window.liveTelemetry.onsets.push(onset);const notes=follower.hit(onset,ctx.currentTime),hit=follower.lastTimingHit;accept(notes);
    if(hit){
      displayTempo.observe(onset.time,60/beatClock.seconds,onset.family);
      pendingPaint.push({index:beatClock.hits.length,played_time:onset.time,status:hit.status,expected_time:onset.time-hit.offset_ms/1000});
    }
  }};
  visibleNotes.clear();pendingPaint=[];markRevision=-1;running=true;busy(true);$('liveFinal').hidden=true;$('liveStatus').textContent=count?'카운트인 뒤 시작합니다':'첫 타격을 기다리고 있습니다';
  drawRecent();
  if(!continuation&&seek===null)resetRecording();
  source.connect(node);
  $('practiceLap').textContent=loop?`${cycle+1}회차 · ${measure}–${end}마디`:'';
  $('practiceProvisional').hidden=false;
  showCue(lead&&seek===null?'lead':'first',true);
  if(!microphone){
    source.connect(ctx.destination);
    Object.assign(window.liveTelemetry,{audioStarted:startAt,fileAt,fileStart,cycle,cursorSamples:[]});
    source.start(fileAt,fileStart);
    if(mapped&&loop)source.stop(beatPlan.endTime);
    source.onended=()=>{if(running&&token===runToken)action(()=>finish(!loop,loop));};
  }
  else window.liveTelemetry.audioStarted=startAt;
  void keepAwake();
  lapDeadline=Infinity;timer=setInterval(scheduleClicks,25);scheduleClicks();paint();syncTargets();
  const lastBpm=beatPlan.segments.at(-1).bpm;
  const seconds=loop?beatPlan.endTime-startAt:once?beatPlan.endTime-startAt+30/lastBpm:mapped?Infinity:600;
  lapDeadline=startAt+seconds;
  $('liveLoopStatus').textContent=loop?`${cycle+1}회차 · ${bpm} BPM · ${measure}~${end}마디`:'';
}
let outcome=null,outcomePoll=null,latestTake=null,unsent=null,selectedCard=0,heardResult=false;
const saveSlot=$('practiceSave').parentElement;
const initialResult=new URLSearchParams(location.search);
const roundId=/^[a-f0-9]{32}$/;
// Tablets and computers keep the score beside the result. Phones show it inside the details.
const besideScore=matchMedia('(min-width: 760px) and (min-height: 481px)');
const scoreFrame=document.querySelector('.score-frame'),scoreHome=scoreFrame.parentElement;

function placeScore(){
  const inside=!!outcome&&!besideScore.matches;
  if(inside===$('resultScoreSlot').contains(scoreFrame))return;
  if(inside)$('resultScoreSlot').append(scoreFrame);
  else scoreHome.insertBefore(scoreFrame,$('liveSilentResult'));
}

function resultButtons(action=null,label=''){
  const button=$('resultAction');
  button.hidden=!action;
  button.textContent=label;
  button.onclick=action?()=>void transport(action):null;
}

function statusText(message,busy=false){
  $('resultStatus').textContent=message;
  $('resultStatus').classList.toggle('busy',busy);
}

function showOutcome(entry){
  outcomePoll?.abort();
  outcome=entry;
  selectedCard=0;
  $('practiceOutcome').hidden=false;
  document.body.classList.add('view-practice-result');
  document.body.classList.remove('result-without-score');
  $('resultQuickSave').append($('practiceSave'));
  clearResultView(entry.title);
  $('liveFinal').hidden=true;
  $('resultCards').replaceChildren();
  $('resultPrimary').hidden=true;
  $('resultAgain').hidden=true;
  resultButtons();
  statusText('');
  placeScore();
  $('practiceOutcome').parentElement.scrollTop=$('practiceOutcome').scrollTop=0;
  drawRecent();
}

function closeOutcome(){
  if(!outcome)return;
  outcomePoll?.abort();
  outcome=null;
  $('practiceOutcome').hidden=true;
  $('liveFinal').hidden=true;
  $('resultPrimary').hidden=true;
  $('resultAgain').hidden=true;
  document.body.classList.remove('view-practice-result','result-without-score');
  saveSlot.insertBefore($('practiceSave'),$('recentPractices'));
  // The result already said how the practice ended.
  $('practiceEnded').textContent=$('liveSilentResult').textContent='';
  placeScore();
  if(reference)history.replaceState({},'',`/live.html?job=${reference.id}`);
  else history.replaceState({},'','/live.html');
  drawRecent();
}

const rangeLabel=(start,end)=>start===end?`${start}마디`:`${start}~${end}마디`;
const choice=(text,click)=>{
  const button=document.createElement('button');
  button.type='button';
  button.className='btn';
  button.textContent=text;
  button.onclick=click;
  return button;
};

let recentOpen=false;
function drawRecent(){
  const nav=$('recentPractices'),rows=recentPractices();
  const items=rows.map(row=>{
    const label=row.status==='done'?'결과 보기':row.status==='failed'?'점검 열기':'분석 중';
    const link=document.createElement('a');
    link.href=resultAddress(row.job,row.id);
    link.className='btn';
    link.textContent=`${label} · ${row.title||'연주 점검'}`;
    link.onclick=event=>{
      if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
      event.preventDefault();
      if(!running&&!finishing)void transport(()=>openOutcome(row));
    };
    return link;
  });
  if(unsent)items.unshift(choice(`다시 보내기 · ${unsent.entry.title}`,()=>void transport(reopenUnsent)));
  const visible=recentOpen?items:items.slice(0,1);
  if(items.length>1){
    const more=choice(recentOpen?'접기':`외 ${items.length-1}개`,()=>{recentOpen=!recentOpen;drawRecent();});
    more.className='btn quiet recent-more';
    more.setAttribute('aria-expanded',String(recentOpen));
    more.setAttribute('aria-label',recentOpen?'최근 결과 접기':`최근 결과 ${items.length-1}개 더 보기`);
    visible.splice(1,0,more);
  }
  const focused=nav.contains(document.activeElement)&&document.activeElement.classList.contains('recent-more');
  nav.replaceChildren(...visible);
  nav.hidden=!!outcome||running||!items.length;
  if(focused)nav.querySelector('.recent-more')?.focus();
}

async function refreshRecent(){
  const rows=recentPractices().filter(row=>!['done','failed'].includes(row.status));
  for(const row of rows){
    let status,title;
    try{
      ({status,title}=await practiceRequest(practicePath(row.job,row.id)));
    }catch(error){
      // A deleted score has no analysis left to wait for. Other errors are tried again.
      if(error.status===404)status='failed';
    }
    if(status!=='done'&&status!=='failed')continue;
    const current=recentPractices().find(item=>item.job===row.job&&item.id===row.id);
    if(current){rememberPractice({...current,status,title:title||current.title},false);drawRecent();}
  }
}
let refreshingRecent=false;
function refreshInBackground(){
  if(refreshingRecent)return;
  refreshingRecent=true;
  void refreshRecent().finally(()=>{refreshingRecent=false;});
}
window.addEventListener('storage',drawRecent);
window.addEventListener('focus',refreshInBackground);
setInterval(refreshInBackground,4500);

function configureReplay(settings){
  $('liveMeasure').value=settings.start;
  $('liveEndMeasure').value=settings.end;
  $('liveStartBpm').value=settings.bpm;
  const percent=Math.round(settings.bpm/scoreData.notation.bpm*1000)/10;
  $('livePercent').value=percent;
  $('liveLoopPercent').value=Math.max(50,Math.min(120,percent));
  $('liveLead').value=settings.lead;
  $('liveLoop').checked=settings.loop;
  $('rangeMode').value=settings.loop?'loop':settings.start===1&&settings.end===barStarts.length?'whole':'once';
  syncLoop();
}

async function replay(settings,original,mode='mic'){
  if(heardResult)await stopListening();
  closeOutcome();
  configureReplay(settings);
  if(mode==='file'){$('liveFile').click();return;}
  nextResultStart={original};
  try{await startPractice('mic');}finally{nextResultStart=null;}
}

async function retryOriginal(){
  const {original:settings,changed,job}=outcome;
  if(!settings||changed||reference?.id!==job)return;
  await replay(settings,settings,settings.mode);
}

async function retrySlow(){
  const {state,changed,job,original}=outcome,{report}=state.result,card=report.cards[selectedCard];
  if(changed||reference?.id!==job||!card)return;
  const {start_bar:start,end_bar:end}=card.practice_range;
  // The target belongs to the first bar of the graded range; keep the score's own tempo changes.
  const written=barStarts[start-1].bpm/barStarts[report.start_bar-1].bpm;
  const bpm=Math.max(20,Math.round(report.target_bpm*written*7)/10);
  await replay({start,end,bpm,lead:1,loop:true},original);
}

async function listenResult(card,button){
  if(heardResult){
    const same=button.getAttribute('aria-pressed')==='true';
    await stopListening();
    if(same)return;
  }
  if(!outcome||running||outcome.changed||reference?.id!==outcome.job)return;
  const settings={start:Number($('liveMeasure').value),end:Number($('liveEndMeasure').value),
    bpm:Number($('liveStartBpm').value),lead:Number($('liveLead').value),loop:$('liveLoop').checked};
  configureReplay({start:card.start_bar,end:card.end_bar,bpm:barStarts[card.start_bar-1].bpm,lead:0,loop:false});
  heardResult=true;
  try{await listen();}finally{
    configureReplay(settings);
    if(!running)heardResult=false;
  }
  const playing=$('resultCards').querySelector(`[data-listen="${card.start_bar}"]`);
  if(running&&playing){playing.textContent='그만';playing.setAttribute('aria-pressed','true');}
}

const conditions=({start,end,bpm})=>
  `${start===1&&end===barStarts.length?'전체':rangeLabel(start,end)} ${Number(bpm.toFixed(1))} BPM으로 다시`;

// Whatever happened to the analysis, the player can start the same practice again.
function offerRetry(entry){
  const again=$('resultAgain'),settings=entry.original;
  again.hidden=!settings||!!entry.changed||reference?.id!==entry.job;
  if(again.hidden)return;
  again.textContent=settings.mode==='file'?'다른 녹음 고르기':'처음부터 다시';
  again.title=conditions(settings);
  again.onclick=()=>void transport(retryOriginal);
}

async function leaveResult(){
  if(heardResult)await stopListening();
  closeOutcome();
  $('liveMic').focus();
}

function showFinal(entry){
  const {state}=entry,result=state.result,report=result.report;
  const usable=!entry.changed&&reference?.id===entry.job;
  document.body.classList.toggle('result-without-score',!usable);
  $('liveFinal').hidden=false;
  renderReport(result,entry.title);
  window.liveTelemetry.precise={id:state.id,summary:result.summary};
  $('resultSaveSlot').append($('practiceSave'));
  statusText(entry.changed?'그 뒤에 악보가 바뀌었어요':'');
  if(usable){
    visibleNotes.clear();
    result.notes.forEach((note,index)=>visibleNotes.set(index,{...note,index}));
    drawMarks();
  }
  $('resultCards').replaceChildren();
  const {cards}=report,settings=entry.original;
  const different=settings.bpm!==report.target_bpm||settings.start!==report.start_bar||settings.end!==report.end_bar;
  offerRetry(entry);
  const primary=$('resultPrimary'),again=$('resultAgain');
  if(usable&&different&&settings.mode!=='file')again.textContent=conditions(settings);
  function select(index){
    selectedCard=index;
    if(cards[index]&&!running){
      $('resultMeasure').value=cards[index].start_bar;
      showBar(cards[index].start_bar);
    }
    for(const button of $('resultCards').querySelectorAll('[data-card]')){
      const chosen=Number(button.dataset.card)===index;
      button.setAttribute('aria-pressed',String(chosen));
      button.parentElement.classList.toggle('chosen',chosen&&usable);
    }
    const selected=cards[index];
    primary.textContent=selected?`${rangeLabel(selected.start_bar,selected.end_bar)} 느리게 반복`:again.textContent;
  }
  cards.forEach((card,index)=>{
    const row=document.createElement('div');
    row.className='result-card';
    const selectButton=document.createElement('button');
    selectButton.type='button';
    selectButton.onclick=()=>select(index);
    const label=document.createElement('strong'),reason=document.createElement('span');
    label.textContent=rangeLabel(card.start_bar,card.end_bar);
    reason.textContent=card.reason;
    const {start_bar:from,end_bar:to}=card.practice_range;
    if(from!==card.start_bar||to!==card.end_bar)reason.textContent+=` · ${rangeLabel(from,to)}로 연습`;
    selectButton.append(label,' ',reason);
    selectButton.dataset.card=index;
    selectButton.disabled=!usable;
    const listenButton=choice('듣기',()=>void transport(()=>listenResult(card,listenButton)));
    listenButton.dataset.listen=card.start_bar;
    listenButton.setAttribute('aria-pressed','false');
    listenButton.setAttribute('aria-label',`${rangeLabel(card.start_bar,card.end_bar)} 악보 듣기`);
    listenButton.disabled=!usable;
    row.append(selectButton,listenButton);
    $('resultCards').append(row);
  });
  $('resultMeasure').value=report.start_bar;
  select(Math.min(selectedCard,Math.max(0,cards.length-1)));
  primary.hidden=!usable;
  primary.onclick=()=>void transport(cards.length?retrySlow:retryOriginal);
  if(!cards.length)again.hidden=true;
  if(!usable)resultButtons(leaveResult,entry.changed?'지금 악보로 연습하기':'연습할 악보 고르기');
  $('resultJump').hidden=!usable;
  $('resultMeasure').max=barStarts.length;
}

async function followOutcome(entry,url){
  outcomePoll?.abort();
  const controller=new AbortController();
  outcomePoll=controller;
  const checkAgain=message=>{
    statusText(message);
    resultButtons(()=>followOutcome(entry,url),'다시 확인');
  };
  resultButtons();
  offerRetry(entry);
  try{
    const state=await pollPractice(url,{signal:controller.signal,update:({message,manual})=>{
      if(outcome!==entry)return;
      statusText(message,true);
      resultButtons(manual?()=>followOutcome(entry,url):null,'다시 확인');
    }});
    if(outcome!==entry||!state)return;
    resultButtons();
    entry.state=state;
    entry.status=state.status;
    entry.title=state.title||entry.title;
    if(state.status==='failed'){
      $('liveFinal').hidden=true;
      statusText(analysisError(state.error));
      if(latestTake?.job===entry.job&&latestTake.file&&latestTake.id===entry.id){
        const take={...latestTake,id:newPracticeId(),attempted:false};
        resultButtons(()=>uploadTake(take,entry),state.stage==='uploading'?'다시 보내기':'다시 시도');
      }
      offerRetry(entry);
    }else{
      const {result}=state,{report}=result;
      const current=await practiceRequest(`/api/jobs/${entry.job}`,{signal:controller.signal});
      if(outcome!==entry)return;
      entry.changed=result.score_revision!=null&&current.revision!==result.score_revision;
      if(!entry.changed&&reference?.id===entry.job&&reference.revision!==current.revision){
        await loadReference(entry.job);
        if(outcome!==entry)return;
      }
      entry.original??={start:report.start_bar,end:report.end_bar,bpm:report.target_bpm,
        lead:1,loop:(state.log?.laps??1)>1,mode:state.log?.mode??'mic'};
      showFinal(entry);
      void showPractice($('liveLog')).catch(()=>{});
    }
    if(roundId.test(entry.id))rememberPractice({id:entry.id,job:entry.job,title:entry.title,status:entry.status,
      range:state.result?.range??entry.range,original:entry.original},false);
  }catch(error){
    if(controller.signal.aborted||outcome!==entry)return;
    if(error.status!==404){
      checkAgain(error.temporary?'다시 연결하고 있어요':'결과를 불러오지 못했어요');
      return;
    }
    $('liveFinal').hidden=true;
    try{
      await practiceRequest(`/api/jobs/${entry.job}`,{signal:controller.signal});
      if(outcome===entry)statusText('연주 점검 결과를 찾을 수 없어요');
    }catch(jobError){
      if(controller.signal.aborted||outcome!==entry)return;
      if(jobError.status!==404){checkAgain('다시 연결하고 있어요');return;}
      statusText('악보가 지워져서 열 수 없어요');
      document.body.classList.add('result-without-score');
      $('resultAgain').hidden=true;
      resultButtons(leaveResult,'다른 악보로 연습하기');
    }
  }
}

async function openOutcome(row){
  if(running||finishing)return;
  const entry={...row};
  showOutcome(entry);
  statusText('결과를 불러오고 있어요',true);
  history.replaceState({},'',resultAddress(entry.job,entry.id));
  if(reference?.id!==entry.job&&await knownReference(entry.job)&&outcome===entry){
    $('liveReference').value=entry.job;
    try{await loadReference(entry.job);}catch{/* The result can still be read without the score. */}
  }
  if(outcome!==entry)return;
  if(latestTake?.job===entry.job&&latestTake.id===entry.id)offerRecording(latestTake.file);
  else resetRecording();
  void followOutcome(entry,practicePath(entry.job,entry.id));
}

async function reopenUnsent(){
  if(!unsent||running||finishing)return;
  const {take,entry}=unsent;
  if(reference?.id!==entry.job&&await knownReference(entry.job)){
    $('liveReference').value=entry.job;
    await loadReference(entry.job);
  }
  showOutcome(entry);
  renderProvisional(take.summary);
  void uploadTake(take,entry);
}

async function uploadTake(take,entry){
  latestTake=take;
  unsent=null;
  if(outcome===entry){
    offerRecording(take.file);
    statusText('녹음을 보내고 있어요',true);
    resultButtons();
    offerRetry(entry);
  }
  try{
    const started=await receivePractice(take);
    entry.id=started.id||take.id;
    take.id=entry.id;
    const row={job:take.job,id:entry.id,title:entry.title,status:'pending',
      range:take.options,original:take.original};
    rememberPractice(row);
    if(outcome===entry){
      history.replaceState({},'',resultAddress(row.job,row.id));
      void followOutcome(entry,started.status_url);
    }
  }catch(error){
    const changed=scoreChanged(error);
    if(!changed)unsent={take,entry};
    if(outcome===entry){
      statusText(uploadError(error));
      if(changed){
        $('resultAgain').hidden=true;
        resultButtons(async()=>{closeOutcome();await references();},'다시 불러오기');
      }else resultButtons(()=>uploadTake(take,entry),'다시 보내기');
    }
  }
  drawRecent();
}

$('resultBack').onclick=()=>void transport(leaveResult);
$('resultDetails').onclick=()=>{
  if(!outcome?.state?.result?.report)return;
  const content=$('resultDetailContent'),opened=content.hidden;
  content.hidden=!opened;
  $('resultDetails').setAttribute('aria-expanded',String(opened));
  $('resultDetails').textContent=opened?'자세히 닫기':'자세히';
  $('practiceOutcome').classList.toggle('details-open',opened);
  if(opened){
    renderDetails(outcome.state.result,outcome.state.log?.silent_ratio);
    showBar(Number($('resultMeasure').value));
    content.scrollIntoView({block:'start'});
    content.focus({preventScroll:true});
  }else $('practiceOutcome').parentElement.scrollTop=0;
  if(renderer&&$('liveScore').clientWidth)drawMarks();
};
function showBar(number){
  if(!outcome||outcome.changed||reference?.id!==outcome.job||!$('liveScore').clientWidth)return;
  const bar=barStarts[number-1];
  if(!bar)return;
  const pane=document.querySelector('.score-scroll');
  fitResizedScore();
  const point=locate(bar.tick);
  if(point)pane.scrollTop+=$('liveScore').getBoundingClientRect().top-pane.getBoundingClientRect().top+point.y-40;
}
$('resultGoTo').onclick=()=>{
  showBar(Number($('resultMeasure').value));
  if(!besideScore.matches)document.querySelector('.score-scroll').scrollIntoView({block:'nearest'});
};
async function finish(submit,repeat=false){
  if(!running)return;
  if(listening){await stopListening();return;}
  running=false;finishing=true;runToken++;clearInterval(timer);cancelAnimationFrame(frame);clickScheduler?.stop();
  releaseWake();
  try{source?.stop?.();}catch{}source?.disconnect();node?.port.postMessage({type:'stop'});node?.disconnect();mute?.disconnect();
  await stopCapture(false);
  highlightNotes(null);kitView.off();accept(follower.advance(ctx.currentTime+.25));drawMarks();window.liveTelemetry.finished=true;
  const playedBpm=displayTempo.value;window.liveTelemetry.finalBpm=playedBpm;
  const finishedRevision=referenceRevision, finishedJob=reference.id, finishedFile=inputFile;
  const finishedOptions=runOptions.detail;
  const summary=beatClock.summary(),silent=silenceSummary(beatClock,beatPlan);
  const targetBpm=finishedOptions.start_bpm??beatClock.targetBpm;
  const take={job:finishedJob,file:finishedFile,options:finishedOptions,bpm:targetBpm,
    silent,mode:runOptions.microphone?'mic':'file',original:originalSettings,summary};
  const reason=$('practiceEnded').textContent;
  try{
    await closeAudio();
    showPlayBar(null,true);
    $('liveStatus').textContent='박자 위주의 빠른 표시를 마쳤습니다';
    if(!repeat&&!$('practiceEnded').textContent)$('practiceEnded').textContent='박자 위주의 빠른 표시를 마쳤습니다';
    $('liveSilentResult').textContent=`클릭 끊김 구간 ${silent.hits}타격 · 맞음 ${silent.ratio==null?'—':(silent.ratio*100).toFixed(1)+'%'}`;
    if(!repeat&&referenceRevision===finishedRevision){
      busy(true,false);
      await preview(false,true);
    }
  }finally{
    finishing=false;
    if(!repeat){busy(false);drawRecent();}
    syncTargets();
  }
  cycleReports.push({cycle:cycle+1,bpm:targetBpm,...summary});
  if(repeat&&runOptions.loop){
    if(take.file?.size)completedTake=take;
    cycle++;
    const passed=summary.hits>0&&summary.ok_ratio>=runOptions.pass;
    if(runOptions.microphone||(!playbackAlignment&&!manualFile)){
      $('liveStartBpm').value=Math.min(400,beatClock.targetBpm+(passed?runOptions.step:0));
      $('livePercent').value=(Number($('liveStartBpm').value)/scoreData.notation.bpm*100).toFixed(1);
    }
    await begin(runOptions.microphone,true);return;
  }
  if(!submit&&!reason)return;
  const selected=runOptions.loop&&(completedTake?.file?.size)?completedTake:take;
  const entry={job:finishedJob,title:reference.title||'연주 점검',original:originalSettings};
  showOutcome(entry);
  if(reason)statusText(reason);
  if(!selected.file?.size){
    statusText(reason||'녹음을 저장하지 못했어요. 마이크를 확인하고 다시 연습해 주세요.');
    offerRetry(entry);
    return;
  }
  selected.id=newPracticeId();
  // An unfinished lap is not graded, so it is not counted either.
  selected.metadata={mode:selected.mode,laps:selected===take?cycle+1:cycle,first_bpm:originalSettings.bpm,
    last_bpm:selected.bpm,silent_ratio:selected.silent.ratio};
  offerRecording(reason&&take.file?.size?take.file:selected.file);
  renderProvisional(selected.summary);
  if(submit&&$('liveDetailed').checked)void uploadTake(selected,entry);
  else{
    resultButtons(()=>uploadTake(selected,entry),reason?'여기까지 결과 보기':'정밀 점검하기');
    offerRetry(entry);
  }
}
async function listen(seek=null,startPaused=false){
  if(running||uploading||finishing||!reference)return;
  if(calibration.busy)throw new Error('지연 보정이 끝난 뒤 시작해 주세요.');
  if(!heardResult)closeOutcome();
  const loop=$('liveLoop').checked,measure=Number($('liveMeasure').value),end=lastBar();
  const lead=Number($('liveLead').value);
  const bpm=loop?scoreData.notation.bpm*Number($('rangeSpeed').value)/100:Number($('liveStartBpm').value);
  if(!Number.isInteger(measure)||!Number.isInteger(end)||!barStarts[measure-1]||!barStarts[end-1]||end<measure||
      !Number.isInteger(lead)||lead<0||lead>4||!Number.isFinite(bpm)||bpm<20||bpm>400)
    throw new Error('시작·끝 마디와 준비 마디, BPM을 확인해 주세요.');
  const training=trainingOptions($('liveSoundBars').value,$('liveSilentBars').value);
  listening=true;busy(true);syncTargets();
  $('liveDetailStatus').textContent='악보 소리를 준비하고 있어요';
  try{
    await openAudio(false);await preview();
    node=null;source=null;follower=null;beatClock=null;visibleNotes.clear();
    window.liveTelemetry={onsets:[],paintEvents:[],finished:false,scoreNotes:[],cursorSamples:[]};
    clickGain=outputGain('clickVolume');scoreGain=outputGain('scoreVolume');
    const play=await makeKit();
    let active,upcoming,previous;
    function prepareLap(from,number,start,endBar,tempo,count,repeat){
      const plan=listeningPlan(barStarts,start,endBar,tempo,from,count,$('repeatLead').checked,number,
        {...training,subdivision:Number($('liveSubdivision').value),audible:$('liveMetronome').checked});
      // Isolate look-ahead audio so an edit just before the boundary can silence its old reservation.
      const notes=ctx.createGain(),click=ctx.createGain();
      if(play.connectBus)play.connectBus(notes);else notes.connect(scoreGain);
      click.connect(clickGain);
      const audio=prepareAudio(plan,start,endBar,play,click,notes,number);
      return {...audio,number,start,end:endBar,tempo,repeat,from,notes,click};
    }
    function nextLap(){
      if($('liveLoop').checked){
        const start=Number($('liveMeasure').value),endBar=Number($('liveEndMeasure').value);
        return prepareLap(active.plan.endTime,active.number+1,start,endBar,
          scoreData.notation.bpm*Number($('rangeSpeed').value)/100,lead,true);
      }
      if(active.repeat&&active.end<barStarts.length){
        const start=active.end+1;
        return prepareLap(active.plan.endTime,active.number+1,start,barStarts.length,
          active.tempo*barStarts[start-1].bpm/barStarts[active.start-1].bpm,0,false);
      }
      return null;
    }
    function pump(audio,now){
      audio.plan.audible=$('liveMetronome').checked;
      audio.clicks.pump();audio.pump(now);
    }
    function update(){
      if(!running)return;
      const now=ctx.currentTime;
      pump(active,now);
      if(now+.15>=active.plan.endTime){
        upcoming??=nextLap();
        if(upcoming)pump(upcoming,now);
      }
      if(now>=active.plan.endTime){
        if(!upcoming){action(stopListening);return;}
        previous=active;active=upcoming;upcoming=null;
        beatPlan=active.plan;
      }
    }
    refreshUpcoming=()=>{
      if(upcoming && ctx.currentTime>=active.plan.endTime)update();
      if(upcoming){
        upcoming.notes.disconnect();upcoming.click.disconnect();
        upcoming=null;
      }
      update();
    };
    function cursor(){
      if(!running)return;
      const now=ctx.state==='suspended'?ctx.currentTime:heardNow(ctx);
      const lap=upcoming&&now>=upcoming.from?upcoming:previous&&now<active.from?previous:active;
      const plan=lap.plan,first=barStarts[lap.start-1];
      const count=plan.now(Math.max(now,plan.at(plan.first).time));
      const segment=plan.segments.findLast(s=>s.time<=now);
      referenceTick=first.tick+(segment?segment.beat*4+(now-segment.time)*segment.bpm/15:(now-plan.startTime)*lap.tempo/15);
      const label=lap.repeat?lap.number+'회째':'';
      if($('lapNumber').textContent!==label)$('lapNumber').textContent=label;
      $('liveLoopStatus').textContent=lap.repeat?lap.number+'회차 · '+lap.start+'~'+lap.end+'마디':'';
      showBeats(count,plan);$('liveCount').textContent=count.label;$('liveCountBar').textContent=count.lead?'준비':count.measure+'마디';
      showPlayBar(count.measure,count.lead);
      $('practiceLap').textContent=lap.repeat?lap.number+'회차 · '+lap.start+'–'+lap.end+'마디':'';
      $('livePosition').textContent=$('liveCountBar').textContent;$('liveBpm').textContent=(segment?.bpm??lap.tempo).toFixed(1);
      const log=window.liveTelemetry.cursorSamples;
      if(log.length<20000)log.push({ctxTime:ctx.currentTime,shown:now,tick:referenceTick,lap:lap.number});
      drawMarks(referenceTick);followRow(referenceTick);highlightNotes(referenceTick);
      driveKit(referenceTick,15/(segment?.bpm??lap.tempo),lap.start,lap.end);
      const scale=first.bpm/lap.tempo;
      showTime(first.seconds*scale+Math.max(0,now-plan.startTime),scoreDuration*scale,count.measure);
      frame=requestAnimationFrame(cursor);
    }
    const countTime=lead*barStarts[measure-1].length*15/bpm;
    if(startPaused){
      await ctx.suspend();
      $('livePause').textContent='계속 재생';
    }
    // A suspended clock can schedule at its exact current time. A running
    // device needs the normal lead time to get audio into its output buffer.
    const from=ctx.currentTime+(startPaused?0:.15)-(seek===null?0:countTime+seek-scoreSeconds(measure));
    active=prepareLap(from,1,measure,end,bpm,lead,loop);
    beatPlan=active.plan;running=true;busy(true);syncTargets();
    drawRecent();
    $('liveStatus').textContent='듣기 중에는 점검하지 않아요';if(!heardResult)$('liveFinal').hidden=true;$('liveGap').textContent='—';
    showCue('listen',true);$('practiceProvisional').hidden=true;void keepAwake();
    update();timer=setInterval(update,25);cursor();
  }catch(e){await stopListening();throw e;}
  finally{$('liveDetailStatus').textContent='';}
}
async function stopListening(){
  highlightNotes(null);kitView.off();running=false;clearInterval(timer);cancelAnimationFrame(frame);
  await closeAudio();showPlayBar(null,true);
  refreshUpcoming=null;listening=false;busy(false);syncTargets();drawMarks();window.liveTelemetry.finished=true;
  drawRecent();
  $('liveStatus').textContent='악보 듣기를 마쳤어요';
  if(heardResult){
    heardResult=false;
    if(outcome?.state)showFinal(outcome);
  }
}
async function transport(fn){
  if(transition)return;transition=true;
  try{await action(fn);}finally{transition=false;}
}
wireAudioControls();
let pedalMode='listen';
attachPedals($('liveSheet'),command=>transport(async()=>{
  if(!reference||uploading)return;
  if(running&&!listening&&runOptions.microphone&&command!=='toggle')return;
  const wasRunning=running;
  if(running)await finish(command==='toggle');
  if(command==='toggle'&&wasRunning)return;
  if(command==='previous'||command==='next'){
    const value=Math.max(1,Math.min(barStarts.length,Number($('liveMeasure').value)+(command==='next'?1:-1)));
    $('liveMeasure').value=value;
    if(Number($('liveEndMeasure').value)<value)$('liveEndMeasure').value=value;
    await preview();
    if(!wasRunning)return;
  }
  if(pedalMode==='listen')await listen();else await startPractice(pedalMode);
}));
// Enter and Space on a focused result control press it. Elsewhere they stay pedal keys.
for(const id of ['practiceOutcome','recentPractices'])$(id).addEventListener('keydown',event=>{
  if([' ','Enter'].includes(event.key)&&event.target.closest('button,a,summary'))event.stopPropagation();
});
$('pedalGroup').append(sheet.querySelector('.sheet-body > fieldset'));
$('liveListen').onclick=()=>transport(()=>{pedalMode='listen';return listen();});
$('livePercent').oninput=()=>{if(scoreData)$('liveStartBpm').value=(scoreData.notation.bpm*Number($('livePercent').value)/100).toFixed(1);syncSettings();};
$('liveLead').oninput=syncSettings;
$('liveLead').onchange=()=>action(preview);
$('repeatLeadBars').oninput=()=>{
  $('liveLead').value=$('repeatLeadBars').value;
  $('liveLead').dispatchEvent(new Event('input'));
};
$('rangeMode').onchange=()=>action(async()=>{
  const mode=$('rangeMode').value;
  if(mode==='whole'){await resetLoop();return;}
  $('liveLoop').checked=mode==='loop';
  syncLoop();
});
$('liveMeasure').onchange=()=>{
  if(Number($('liveMeasure').value)>Number($('liveEndMeasure').value))$('liveEndMeasure').value=$('liveMeasure').value;
  syncTargets();action(preview);
};
function syncLoop(){
  pendingEnd=false;
  if($('liveLoop').checked)selectedRange=true;
  refreshUpcoming?.();syncTargets();
}
// Turning loop listening off (초기화 or the 반복 toggle) clears the range and, while
// listening, restarts the whole score from the first bar at the normal speed.
function resetLoop(){
  selectedRange=false;$('liveLoop').checked=false;$('rangeMode').value='whole';
  $('liveMeasure').value=1;$('liveEndMeasure').value=barStarts.length;syncLoop();
  if(listening)return seekTo(0);
}
$('loopToggle').onclick=()=>action(async()=>{
  if($('liveLoop').checked)return resetLoop();
  $('liveLoop').checked=true;syncLoop();
});
$('rangeClear').onclick=()=>action(resetLoop);
$('rangeListen').onclick=()=>transport(()=>{
  $('liveLoop').checked=true;syncLoop();pedalMode='listen';
  sheet.close();
  if(!listening)return listen();
});
for(let percent=50;percent<=120;percent+=5)$('rangeSpeed').add(new Option(percent+'%',percent));
$('rangeSpeed').value='100';
$('rangeSpeed').onchange=()=>action(async()=>{if(listening&&$('liveLoop').checked)await seekTo(scoreSeconds(Number($('liveMeasure').value)));else refreshUpcoming?.();});
$('repeatLead').onchange=()=>refreshUpcoming?.();
$('liveLoopPercent').onchange=syncTargets;
$('liveLoop').onchange=syncLoop;$('liveEndMeasure').onchange=()=>{syncTargets();action(preview);};
$('liveLogReload').onclick=()=>action(()=>showPractice($('liveLog')));action(()=>showPractice($('liveLog')));
$('liveStartBpm').oninput=()=>{if(scoreData)$('livePercent').value=(Number($('liveStartBpm').value)/scoreData.notation.bpm*100).toFixed(1);syncSettings();};
$('liveReload').onclick=()=>action(()=>{closeOutcome();return references();});
$('liveReference').onchange=()=>{closeOutcome();syncDelete();action(()=>loadReference($('liveReference').value));};
let manualFile=false;
for(const id of ['liveOffset','liveStartBpm','livePercent'])$(id).addEventListener('input',()=>{
  if(selectedFile){manualFile=true;resetAlignment('수동 맞춤 · 입력한 시작 위치와 빠르기를 사용해요');}
});
$('alignAgain').onclick=()=>{manualFile=false;matchFile(true);};
function selectRecording(file){
  manualFile=false;decodedFile=null;selectedFile=file;
  pedalMode=file?'file':'listen';$('liveFileName').textContent=file?.name||'';
  $('livePlay').hidden=!file;$('liveMic').hidden=!!file;$('returnToMic').hidden=!file;
  matchFile();
}
$('liveFile').onchange=()=>selectRecording($('liveFile').files[0]);
$('returnToMic').onclick=()=>{$('liveFile').value='';selectRecording();};
$('chooseRecording').hidden=!fileSupported();
const micAvailability=$('micAvailability');
micAvailability.textContent=microphoneIssue();
micAvailability.hidden=!micAvailability.textContent;
$('chooseRecording').onclick=$('recoveryFile').onclick=()=>$('liveFile').click();
$('micRetry').onclick=()=>transport(()=>startPractice('mic'));
async function startPractice(mode){
  if(!reference||running||uploading||finishing)return;
  closeOutcome();
  pedalMode=mode;busy(true);
  await begin(mode==='mic');
}
$('livePlay').onclick=()=>{if(!selectedFile){$('liveFile').click();return;}transport(()=>startPractice('file'));};
$('liveMic').onclick=()=>transport(()=>startPractice('mic'));
$('liveStop').onclick=()=>transport(()=>finish(true));
$('liveMicHint').textContent=isSecureContext&&navigator.mediaDevices?.getUserMedia?'PC의 localhost에서는 마이크를 바로 쓸 수 있어요.':'아이폰에서 마이크를 쓰려면 https 연결이 필요해요. 지금은 녹음 파일로 볼 수 있어요';
$('liveZoom').onchange=()=>{renderLayout();drawMarks();};
function fitResizedScore(){
  if(!renderer?.GraphicSheet||!reference||!$('liveScore').clientWidth||renderedScoreWidth===$('liveScore').clientWidth)return;
  renderLayout();
  drawMarks(running?referenceTick:null);
  if(running)followRow(referenceTick);
}
const scoreResize=new ResizeObserver(fitResizedScore);
scoreResize.observe(document.querySelector('.score-scroll'));
besideScore.addEventListener('change',placeScore);
window.addEventListener('pagehide',()=>{
  alignmentRequest?.abort();
  if(captureRun)noteHiddenCapture();
  else if(running)void finish(false);
  releaseWake();
});
$('livePause').onclick=()=>transport(togglePause);
$('liveSeek').oninput=()=>{scrubbing=true;};
$('liveSeek').onpointerup=$('liveSeek').onpointercancel=()=>{scrubbing=false;};
$('liveSeek').onchange=()=>{const position=Number($('liveSeek').value);scrubbing=false;transport(()=>seekTo(position));};
$('quickPlay').onclick=()=>{ $('liveSheet').close(); transport(()=>pedalMode==='listen'?listen():startPractice(pedalMode)); };
const previousPage = document.referrer && new URL(document.referrer);
if (previousPage && previousPage.origin === location.origin && history.length > 1 &&
    ['/', '/index.html', '/scores.html', '/beat.html'].includes(previousPage.pathname)) {
  const back = document.querySelector('.back-link');
  back.href = previousPage.href;
  back.textContent = '‹ 뒤로';
  back.setAttribute('aria-label', '이전 화면으로 돌아가기');
  back.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    history.back();
  });
  if(['/', '/index.html'].includes(previousPage.pathname)){
    const link=$('resultSource');
    link.href=previousPage.href;
    link.hidden=false;
    link.onclick=event=>{
      if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
      event.preventDefault();
      history.back();
    };
  }
}
window.liveTest={position:locate,calibration,get timing(){return beatClock;},get plan(){return beatPlan;},get cycles(){return cycleReports;},get follower(){return follower;},get context(){return ctx;},get running(){return running;},get renderer(){return renderer;},begin,finish};
action(async()=>{
  const job=initialResult.get('job'),id=initialResult.get('practice');
  const wanted=roundId.test(job||'')&&roundId.test(id||'')?
    recentPractices().find(row=>row.job===job&&row.id===id)??{job,id}:null;
  if(wanted){
    showOutcome(wanted);
    statusText('결과를 불러오고 있어요',true);
  }
  try{await references();}
  finally{
    drawRecent();
    if(wanted)await openOutcome({...wanted,title:wanted.title??(reference?.id===job?reference.title:null)});
  }
  refreshInBackground();
});

// The bar follows what is heard, not what is scheduled: subtract the device's
// audio output delay (getOutputTimestamp when available, else output/base latency)
// plus the viewer's own adjustment (e.g. Bluetooth earphones).
const cursorDelayKey='drumscribe.cursorDelayMs';
let cursorDelayMs=0;
try {cursorDelayMs=Number(localStorage.getItem(cursorDelayKey))||0;} catch {cursorDelayMs=0;}
function showCursorDelay(){const input=$('cursorDelay'),out=$('cursorDelayOut');if(input)input.value=String(cursorDelayMs);if(out)out.textContent=`${cursorDelayMs}ms`;}
showCursorDelay();
$('cursorDelay')?.addEventListener('input',event=>{cursorDelayMs=Number(event.target.value)||0;showCursorDelay();try {localStorage.setItem(cursorDelayKey,String(cursorDelayMs));} catch {}});
// iOS Safari advances currentTime in coarse steps and its output timestamps jump,
// which made the bar shake. Interpolate between steps with performance.now(),
// and never step backwards by a few ms.
let clockAnchor=null,lastHeard=-Infinity,fixedLatency=null,latencyFor=null;
function heardNow(audio){
  const t=audio.currentTime,p=performance.now()/1000;
  if(!clockAnchor||clockAnchor.audio!==audio||t!==clockAnchor.t||p-clockAnchor.p>.25)clockAnchor={audio,t,p};
  let now=clockAnchor.t+Math.min(p-clockAnchor.p,.1);
  if(latencyFor!==audio){latencyFor=audio;fixedLatency=0;lastHeard=-Infinity;} // reported output latency over-corrected on iOS Safari (bar lagged ~half a beat); only the viewer's own adjustment applies
  let heard=now-fixedLatency-cursorDelayMs/1000;
  if(heard<lastHeard&&lastHeard-heard<.15)heard=lastHeard;
  lastHeard=heard;
  return heard;
}
window.__heardNow=heardNow;

// Colour the notes the bar is on; they go back to black once the bar moves on.
let litNotes=[];
function highlightNotes(tick){
  let next=[];
  if(tick!=null&&geometry.length){
    const at=tick-displayBase+displayLeadTicks;let low=0,high=geometry.length-1;
    while(low<high){const mid=(low+high+1)>>1;if(geometry[mid].tick<=at+1e-6)low=mid;else high=mid-1;}
    const here=geometry[low];
    if(here&&here.tick<=at+1e-6&&at-here.tick<Math.min(2,Math.max(.5,(geometry[low+1]?.tick??here.tick+4)-here.tick)))next=here.els||[];
  }
  if(next===litNotes||(next.length===litNotes.length&&next.every((el,i)=>el===litNotes[i])))return;
  for(const el of litNotes)el.classList.remove('note-now');
  for(const el of next)el.classList.add('note-now');
  litNotes=next;
}

// Delete the chosen score from the practice list (PDF scores are removed from the 악보 tab too).
let practiceRows=new Map();
function syncDelete(){const b=$('liveDelete');if(b)b.disabled=running||!practiceRows.get($('liveReference').value);}
$('liveDelete').onclick=()=>action(async()=>{
  const row=practiceRows.get($('liveReference').value);if(!row||running)return;
  const pdf=Boolean(row.score_id);
  const note=(pdf?`악보 탭의 PDF 악보와 확정한 버전 ${row.versions??1}개, 녹음으로 점검한 자세한 결과가 모두 지워져요.`:'이 채보 결과와 녹음으로 점검한 자세한 결과가 지워져요.')+' 연습 기록의 날짜와 수치는 남아요.';
  if(!confirm(`「${row.name??row.title}」을(를) 지울까요?
${note} 되돌릴 수 없어요.`))return;
  await request(pdf?`/api/scores/${row.score_id}/delete`:`/api/jobs/${row.id}/delete`,{method:'POST'});
  rememberReference(null);history.replaceState({},'','/live.html');location.reload();
});

$('kitToggle').onclick=()=>{
  kitOn=!kitOn;
  try{localStorage.setItem('drumscribe.kit',kitOn?'1':'0');}catch{}
  const width=$('liveScore').clientWidth;
  syncKit();
  if(!kitOn)kitView.off();
  // A side-by-side layout changes the score width, so engrave it again.
  if(renderer&&Math.abs($('liveScore').clientWidth-width)>1){renderLayout();drawMarks(running?referenceTick:null);}
};
$('scoreFocus').onclick=()=>{
  if(document.body.classList.contains('active-session')||shortLandscape.matches){
    const zoom=$('liveZoom');
    zoom.value=zoom.value==='large'?'fit':'large';
    renderLayout();drawMarks(running?referenceTick:null);syncCompact();
    return;
  }
  const compact=document.body.classList.contains('compact');
  scoreFocus=!compact;
  try{localStorage.setItem('drumscribe.scoreFocus',scoreFocus?'1':'0');}catch{}
  syncCompact();
};
syncCompact();
