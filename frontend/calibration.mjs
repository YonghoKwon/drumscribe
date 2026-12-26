import {OnsetDetector,LIVE_PARAMETERS} from './live-engine.mjs?v=round-b1';
import {scheduleClick,median} from './timing-engine.mjs?v=round-b1';
import {forCapture,forPlayback} from './audio-session.mjs';

const mean=a=>a.reduce((s,v)=>s+v,0)/a.length;
export function manualLatency(expected,observed){
  const used=new Set(),offsets=[];
  for(const time of expected){let best=-1;
    for(let i=0;i<observed.length;i++)if(!used.has(i)&&Math.abs(observed[i]-time)<=.25&&(best<0||Math.abs(observed[i]-time)<Math.abs(observed[best]-time)))best=i;
    if(best>=0){used.add(best);offsets.push((observed[best]-time)*1000);}
  }
  if(offsets.length!==8)throw new Error(`8번 중 ${offsets.length}번을 찾았어요. 헤드폰을 쓰고 8번 모두 친 뒤 다시 해 주세요.`);
  const latencyMs=mean(offsets),spreadMs=Math.sqrt(mean(offsets.map(x=>(x-latencyMs)**2)));
  if(spreadMs>35||latencyMs<0||latencyMs>250)throw new Error('타격이 고르지 않거나 클릭이 섞였어요. 헤드폰을 쓰고 다시 해 주세요.');
  return {latencyMs,spreadMs,offsets,method:'manual-eight'};
}

export function loopbackLatency(pcm,sr,expected){
  const length=Math.round(.012*sr),decay=Math.log(.0001/.035)/.012;
  const cosine=Float64Array.from({length},(_,i)=>Math.cos(2*Math.PI*2400*i/sr)*Math.exp(decay*i/sr));
  const sine=Float64Array.from({length},(_,i)=>Math.sin(2*Math.PI*2400*i/sr)*Math.exp(decay*i/sr));
  const amplitude=sample=>{let re=0,im=0;for(let i=0;i<length;i++){const x=pcm[sample+i]||0;re+=x*cosine[i];im+=x*sine[i];}return Math.hypot(re,im);};
  const offsets=[];
  for(const time of expected){
    const first=Math.max(0,Math.round(time*sr)),last=Math.min(pcm.length-length,Math.round((time+.5)*sr));
    const step=Math.max(1,Math.round(sr*.001));let at=first,best=-1;
    for(let i=first;i<=last;i+=step){const v=amplitude(i);if(v>best){best=v;at=i;}}
    const coarse=at;
    for(let i=Math.max(first,coarse-step);i<=Math.min(last,coarse+step);i++){const v=amplitude(i);if(v>best){best=v;at=i;}}
    const background=[];for(let i=Math.max(0,first-Math.round(.25*sr));i<first-length;i+=step*5)background.push(amplitude(i));
    if(best<=Math.max(1e-5,median(background)*6))throw new Error('스피커 클릭을 찾지 못했어요. 스피커와 마이크를 확인하고 다시 해 주세요.');
    offsets.push((at/sr-time)*1000);
  }
  const latencyMs=median(offsets),spreadMs=Math.sqrt(mean(offsets.map(x=>(x-latencyMs)**2)));
  if(offsets.length!==8||spreadMs>8)throw new Error('왕복 지연이 일정하지 않아요. 조용한 곳에서 스피커 볼륨을 맞춰 다시 해 주세요.');
  return {latencyMs,spreadMs,offsets,method:'speaker-loopback-eight'};
}

export function levelProfile(pcm,sr,sections){
  const detector=new OnsetDetector(sr),quiet=[[],[],[]],hits=[[],[],[]],rms=[];
  const names=['kick','snare','cymbal'];
  for(let i=0;i<pcm.length;i+=128){
    const time=i/sr;
    for(const e of detector.process(pcm.subarray(i,i+128))){const b=names.indexOf(e.family);if(b>=0&&time>=sections[b].start&&time<sections[b].end)hits[b].push(e.strength);}
    if(time<2)detector.bands.forEach((b,j)=>quiet[j].push(b.previous));
  }
  for(const section of [{start:0,end:2},...sections]){
    const a=pcm.subarray(Math.round(section.start*sr),Math.round(section.end*sr));rms.push(Math.sqrt(a.reduce((s,x)=>s+x*x,0)/Math.max(1,a.length)));
  }
  if(hits.some(a=>a.length<2))throw new Error('각 묶음을 두 번 이상 찾아야 해요. 킥·스네어·하이햇 순서로 다시 쳐 주세요.');
  const minimumFluxByBand=quiet.map((a,i)=>{a.sort((x,y)=>x-y);return Math.max(LIVE_PARAMETERS.minimumFlux,(a[Math.floor(a.length*.95)]||0)*3,median(hits[i])*.08);});
  return {minimumFluxByBand,noiseRms:rms[0],groupRms:rms.slice(1),counts:hits.map(a=>a.length)};
}

const STORE='drumscribe.microphone-calibration.v1',SELECTED='drumscribe.microphone-choice.v1';
export function profileKey(input,output,sr){return JSON.stringify([input.deviceId,input.groupId||'',output?.deviceId||'default',output?.groupId||'',output?.label||'',sr]);}
export function loadProfile(storage,key){const all=JSON.parse(storage.getItem(STORE)||'{}');return all[key]||{latencyMs:0};}
export function saveProfile(storage,key,value){const all=JSON.parse(storage.getItem(STORE)||'{}');all[key]={...value,savedAt:new Date().toISOString()};storage.setItem(STORE,JSON.stringify(all));return all[key];}

export function attachCalibration(sheet,isPracticing){
  const field=document.createElement('fieldset');field.innerHTML=`<legend>지연 보정</legend>
    <label class="row"><span>마이크<small>기기와 방이 바뀌면 다시 보정해 주세요</small></span><select data-cal="device" aria-label="보정할 마이크"><option value="">기본 마이크</option></select></label>
    <p class="hint" data-cal="saved">저장된 보정은 마이크 입력에 적용돼요.</p>
    <button class="btn" type="button" data-cal="auto">스피커 클릭으로 자동 보정</button>
    <button class="btn" type="button" data-cal="manual">클릭에 맞춰 8번 치기</button>
    <button class="btn" type="button" data-cal="levels">소리 크기 맞추기 (선택)</button>
    <button class="btn" type="button" data-cal="cancel" disabled>보정 취소</button>
    <button class="btn quiet" type="button" data-cal="reset">이 기기 보정 지우기</button>
    <p class="hint">자동 보정은 스피커 소리가 마이크에 들리게 해 주세요. 수동 보정은 헤드폰을 쓰고 준비 2박 뒤 8번 쳐 주세요. 수동 결과에는 치는 습관도 포함돼요. 기기·스피커·거리·볼륨이 바뀌면 다시 보정해 주세요.</p>
    <p class="hint" data-cal="status" role="status" aria-live="polite"></p>`;
  sheet.querySelector('.sheet-body').append(field);
  const get=name=>field.querySelector(`[data-cal="${name}"]`),status=text=>get('status').textContent=text;
  let busy=false,abort,activeKey;
  try{get('device').value=localStorage.getItem(SELECTED)||'';}catch{status('브라우저 저장소를 사용할 수 없어 보정 저장이 제한돼요.');}
  async function devices(){
    const selected=get('device').value||localStorage.getItem(SELECTED)||'';
    const inputs=(await navigator.mediaDevices?.enumerateDevices()||[]).filter(x=>x.kind==='audioinput');
    get('device').replaceChildren(new Option('기본 마이크',''),...inputs.filter(x=>x.deviceId!=='default').map((x,i)=>new Option(x.label||`마이크 ${i+1}`,x.deviceId)));
    if(inputs.some(x=>x.deviceId===selected))get('device').value=selected;
  }
  function constraints(){return {audio:{deviceId:get('device').value?{exact:get('device').value}:undefined,echoCancellation:false,noiseSuppression:false,autoGainControl:false}};}
  async function resolve(stream,context){
    const all=await navigator.mediaDevices.enumerateDevices(),track=stream.getAudioTracks()[0],settings=track.getSettings();
    const input={...settings,label:track.label},output=all.find(x=>x.kind==='audiooutput'&&x.deviceId===(context.sinkId||'default'));
    activeKey=profileKey(input,output,context.sampleRate);const profile=loadProfile(localStorage,activeKey);
    get('saved').textContent=`${track.label||'이 마이크'} · 보정 ${(profile.latencyMs||0).toFixed(1)}ms${profile.levels?' · 소리 크기 저장됨':''}`;
    return profile;
  }
  function lock(value){busy=value;for(const button of field.querySelectorAll('button,select'))button.disabled=value;get('cancel').disabled=!value;}
  async function capture(kind){
    if(busy||isPracticing())throw new Error('연습을 끝낸 뒤 보정해 주세요.');
    lock(true);abort=new AbortController();let context,stream,node,source,ticker;
    try{
      status('마이크를 연결하고 있어요.');
      forCapture();
      context=new AudioContext({latencyHint:'interactive',sampleRate:44100});await context.resume();
      stream=await navigator.mediaDevices.getUserMedia(constraints());const previous=await resolve(stream,context);await devices();
      if(abort.signal.aborted)throw new Error('보정을 취소했어요.');
      await context.audioWorklet.addModule(new URL('./calibration-worklet.mjs',import.meta.url));node=new AudioWorkletNode(context,'calibration-capture');
      const mute=context.createGain();mute.gain.value=0;node.connect(mute).connect(context.destination);source=context.createMediaStreamSource(stream);source.connect(node);
      const chunks=[];node.port.onmessage=e=>chunks.push(e.data);
      const begin=context.currentTime+.5,count=kind==='manual'?10:8,times=[];
      if(kind!=='levels')for(let i=0;i<count;i++){const time=begin+i*.75;times.push(time);scheduleClick(context,{time,strong:false});}
      const sections=[0,1,2].map(i=>({start:begin+2+i*3,end:begin+5+i*3}));
      const end=kind==='levels'?begin+11:times.at(-1)+.7;
      if(abort.signal.aborted)throw new Error('보정을 취소했어요.');
      ticker=setInterval(()=>{const now=context.currentTime;
        if(kind==='levels')status(now<begin+2?'조용히 기다려 주세요 · 방 잡음 측정':`${['킥','스네어','하이햇'][Math.min(2,Math.max(0,Math.floor((now-begin-2)/3)))]}을 몇 번 쳐 주세요`);
        else if(kind==='manual'){const beat=Math.floor((now-begin)/.75);status(beat<2?'준비 2박 · 헤드폰 클릭을 들어 주세요':`${Math.min(8,beat-1)} / 8번 · 클릭에 맞춰 쳐 주세요`);}
        else status('스피커 클릭 8번을 듣고 있어요 · 조용히 기다려 주세요');
      },100);
      await new Promise((ok,no)=>{const timeout=setTimeout(ok,Math.max(0,end-context.currentTime)*1000);abort.signal.addEventListener('abort',()=>{clearTimeout(timeout);no(new Error('보정을 취소했어요.'));},{once:true});});
      if(abort.signal.aborted)throw new Error('보정을 취소했어요.');
      const base=chunks[0]?.time;if(base==null)throw new Error('마이크 입력을 받지 못했어요.');
      const pcm=new Float32Array(Math.ceil((end-base)*context.sampleRate));
      for(const c of chunks){const at=Math.round((c.time-base)*context.sampleRate);if(at>=0&&at<pcm.length)pcm.set(c.samples.subarray(0,pcm.length-at),at);}
      let value;
      if(kind==='auto')value={...previous,...loopbackLatency(pcm,context.sampleRate,times.map(t=>t-base))};
      else if(kind==='manual'){
        const detector=new OnsetDetector(context.sampleRate),observed=[];
        for(const t of times)detector.excludeClick(t-base+(previous.latencyMs||0)/1000);
        for(let i=0;i<pcm.length;i+=128)for(const e of detector.process(pcm.subarray(i,i+128)))if(!observed.length||e.time-observed.at(-1)>.030)observed.push(e.time);
        value={...previous,...manualLatency(times.slice(2).map(t=>t-base),observed)};
      }else value={...previous,levels:levelProfile(pcm,context.sampleRate,sections.map(s=>({start:s.start-base,end:s.end-base})))};
      saveProfile(localStorage,activeKey,value);await resolve(stream,context);
      status(kind==='levels'?`소리 크기를 저장했어요 · 방 잡음 RMS ${value.levels.noiseRms.toFixed(5)}`:`지연 ${value.latencyMs.toFixed(1)}ms를 저장했어요 · 흔들림 ${value.spreadMs.toFixed(1)}ms`);
      return value;
    }finally{clearInterval(ticker);node?.disconnect();source?.disconnect();stream?.getTracks().forEach(t=>t.stop());await context?.close();if(!isPracticing())forPlayback();lock(false);}
  }
  for(const kind of ['auto','manual','levels'])get(kind).onclick=()=>capture(kind).catch(e=>status(e.message));
  get('cancel').onclick=()=>abort?.abort();
  get('device').onchange=()=>{localStorage.setItem(SELECTED,get('device').value);activeKey=null;get('saved').textContent='선택한 마이크의 저장값은 연결할 때 확인해요.';};
  get('reset').onclick=async()=>{if(isPracticing())return status('연습을 끝낸 뒤 지워 주세요.');let stream,context;
    try{forCapture();stream=await navigator.mediaDevices.getUserMedia(constraints());context=new AudioContext({sampleRate:44100});await resolve(stream,context);const all=JSON.parse(localStorage.getItem(STORE)||'{}');delete all[activeKey];localStorage.setItem(STORE,JSON.stringify(all));await resolve(stream,context);status('이 기기의 보정을 지웠어요.');}
    catch(e){status(e.message);}finally{stream?.getTracks().forEach(t=>t.stop());await context?.close();if(!isPracticing())forPlayback();}};
  devices().catch(e=>status(e.message));
  navigator.mediaDevices?.addEventListener('devicechange',()=>devices().catch(e=>status(e.message)));
  window.addEventListener('pagehide',()=>abort?.abort());
  return {constraints,resolve,capture,get busy(){return busy;},async configure(node,stream,context){const p=await resolve(stream,context);node.port.postMessage({type:'configure',latencySeconds:(p.latencyMs||0)/1000,parameters:p.levels?{minimumFluxByBand:p.levels.minimumFluxByBand}:{}});return p;}};
}
