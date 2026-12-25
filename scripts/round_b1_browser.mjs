// ROUND-B1 U1 and both tempo check modes end to end, on an own server with a synthesised microphone.
// Run from the repo root after `python scripts/round_b1_fixture.py`.
//   node scripts/round_b1_browser.mjs <393|852|1180|flows>
//   node scripts/round_b1_browser.mjs session [tree]   only the iPhone audio session check
import {cpSync,rmSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve} from 'node:path';
import {server,chrome,stopAll} from './round_k1_cdp.mjs';

const part=process.argv[2];
const SIZES={393:[393,852],852:[852,393],1180:[1180,820]};
const PORT={393:8801,852:8802,1180:8803,flows:8804,session:8805}[part],DEBUG=PORT+40;
const OUT=resolve('var/qa/round-b1'),SHOTS=`${OUT}/screens`;
mkdirSync(SHOTS,{recursive:true});mkdirSync(resolve('var/qa/round-k1'),{recursive:true});
const report={},failures=[];
const gate=(ok,text)=>{if(!ok)failures.push(text);return ok;};

// Overflow, covered or small controls on the screen as it stands.
const MEASURE=`(()=>{
  const main=document.querySelector('main'),root=document.querySelector('dialog[open]')??document.body;
  const overflow=Math.max(document.documentElement.scrollWidth-innerWidth,main.scrollWidth-main.clientWidth,0);
  const covered=[],small=[],top=main.scrollTop;
  for(const el of root.querySelectorAll('button,select,summary,a,label.btn,input:not([type=radio]):not([type=checkbox]):not([type=file]),.segment label,label.row')){
    const style=getComputedStyle(el);if(!el.getClientRects().length||style.visibility==='hidden'||el.closest('[hidden]')||el.closest('details:not([open])')&&!el.matches('summary'))continue;
    el.scrollIntoView({block:'center'});const r=el.getBoundingClientRect(),name=el.id||el.textContent.trim().slice(0,20)||el.tagName;
    if(r.width<43.5||r.height<43.5)small.push(name+' '+Math.round(r.width)+'x'+Math.round(r.height));
    if(el.disabled)continue;
    const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
    if(!hit||!(el===hit||el.contains(hit)))covered.push(name);
  }
  main.scrollTop=top;
  return {overflow,covered,small};
})()`;

async function open(b,url,[width,height]){
  await b.send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<900});
  await b.go(url+'/beat.html');
  await b.wait("!!window.beatTest&&beatScore.options.length>1");
}
async function picture(b,name){
  const {data}=await b.send('Page.captureScreenshot',{format:'png'});
  writeFileSync(`${SHOTS}/${name}.png`,Buffer.from(data,'base64'));
}
async function screen(b,name,[width,height],{full=false}={}){
  await b.sleep(150);
  const m=await b.js(MEASURE);report[`${name}-${width}x${height}`]=m;
  gate(!m.overflow&&!m.covered.length&&!m.small.length,`U1 ${name} ${width}x${height} ${JSON.stringify(m)}`);
  await picture(b,`${width}x${height}-${name}`);
  if(!full)return;
  const tall=await b.js("Math.ceil(document.querySelector('main').scrollHeight+200)");
  await b.send('Emulation.setDeviceMetricsOverride',{width,height:tall,deviceScaleFactor:1,mobile:width<900});
  await b.sleep(300);await picture(b,`${width}x${height}-${name}-full`);
  await b.send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<900});
  await b.sleep(300);
}
async function upload(b,path){
  const {root}=await b.send('DOM.getDocument');
  const {nodeId}=await b.send('DOM.querySelector',{nodeId:root.nodeId,selector:'#beatFile'});
  await b.send('DOM.setFileInputFiles',{nodeId,files:[path]});
}
const shown=name=>`document.body.dataset.screen===${JSON.stringify(name)}`;
const pick=mode=>`(document.querySelector('[name=beatModeChoice][value=${mode}]').click(),true)`;
// Holds the upload until release(), or answers it with an error once.
const HOLD=`(()=>{const real=window.fetch;window.gate_=new Promise(r=>window.release=r);
  window.fetch=async(url,init)=>{if(url==='/api/beat-check')await gate_;return real(url,init);};window.realFetch=real;return true;})()`;
const BREAK=`(()=>{const real=window.fetch;let once=true;window.fetch=(url,init)=>{
  if(url==='/api/beat-check'&&once){once=false;return Promise.resolve(new Response('{}',{status:500}));}return real(url,init);};return true;})()`;
const PICK_SCORE="(beatScore.selectedIndex=1,beatScore.onchange(),beatBpm.value)";

async function sizes(b,url,size){
  const tag=String(size[0]);
  await open(b,url,size);
  await b.js("localStorage.clear()");await open(b,url,size);
  await screen(b,'1-setup',size,{full:true});
  await b.js("document.querySelector('[data-sheet]').click()");await screen(b,'2-settings',size);
  await b.js("document.querySelector('dialog [data-close]').click()");

  // Realtime, fed by the synthesised microphone.
  await b.js(PICK_SCORE);await b.js('beatStart.click()');await b.wait(shown('live'));
  await screen(b,'3-live-waiting',size);
  await b.sleep(13000);
  await screen(b,'4-live',size,{full:size[0]<900});
  const live=await b.js(`(()=>{const el=liveBpm,style=getComputedStyle(el),c=document.createElement('canvas').getContext('2d');
    c.font=style.fontWeight+' '+style.fontSize+' '+style.fontFamily;const m=c.measureText(el.textContent);
    return {bpm:el.textContent,word:liveWord.textContent,steady:liveSteady.textContent,ref:liveRef.textContent,digits:m.actualBoundingBoxAscent+m.actualBoundingBoxDescent,
      bottom:document.querySelector('.live-note').getBoundingClientRect().bottom,view:document.querySelector('main').getBoundingClientRect().bottom,line:!!document.querySelector('#liveTrace polyline')}})()`);
  report['live-'+tag]=live;
  gate(Math.abs(Number(live.bpm)-100)<=3&&live.line,`live ${tag} ${JSON.stringify(live)}`);
  gate(size[0]!==393||live.digits>=96,`digit height ${live.digits}`);
  gate(live.bottom<=live.view+1,`live ${tag} content below the fold ${live.bottom} > ${live.view}`);
  await b.sleep(14000);
  await b.js(HOLD);await b.js('beatStop.click()');await b.wait(shown('analysing'));
  await screen(b,'6-analysing',size);
  await b.js('release()');await b.wait(shown('result'),60);await b.sleep(400);
  await screen(b,'7-result-score',size,{full:true});
  report['result-'+tag]=await b.js("({message:resultMessage.textContent,start:resultStart.textContent,range:scoreRange.textContent,spots:[...spotList.querySelectorAll('span')].map(e=>e.textContent)})");

  // A take the chosen score does not explain: the player may name the start bar.
  await b.js('beatHome.click()');await b.js(PICK_SCORE);await upload(b,`${OUT}/take-plain.wav`);await b.wait(shown('result'),60);await b.sleep(400);
  gate(await b.js("!startBarForm.hidden&&beatTest.result.score.state==='unmatched'&&scoreCard.hidden"),'start bar offered');
  await screen(b,'7-result-unmatched',size);
  await b.js("(window.before_=beatTest.result,startBar.value=3,startBarForm.querySelector('button').click(),true)");
  await b.wait(`${shown('result')}&&beatTest.result!==window.before_`,60);await b.sleep(400);
  gate(await b.js("beatTest.result.score.state==='unmatched'&&startBarNote.textContent.startsWith('3마디')"),'start bar that does not fit');
  await b.js("startBarForm.scrollIntoView({block:'center'})");await picture(b,`${size[0]}x${size[1]}-7-result-unmatched-bar`);
  await screen(b,'7-result-unmatched-bar-given',size);

  // Recording screen, then a file without a score.
  await b.js('beatHome.click()');await b.js(pick('practice'));await b.js("beatScore.value='';beatScore.onchange();beatBpm.value=''");
  await b.js('beatStart.click()');await b.wait(shown('recording'));await b.sleep(3500);
  await screen(b,'5-recording',size);
  gate(await b.js("parseFloat(recordLevel.style.width)>=0&&recordElapsed.textContent!=='0:00'"),'recording meter');
  await b.js('beatTest.stop()');await b.wait(`${shown('result')}||${shown('failure')}`,60);
  await b.js('beatHome.click()');
  await b.js("beatBpm.value=100");await upload(b,`${OUT}/take-plain.wav`);await b.wait(shown('result'),60);await b.sleep(400);
  await screen(b,'8-result-plain',size,{full:true});
  await b.js('beatHome.click()');await upload(b,`${OUT}/take-short.wav`);await b.wait(shown('failure'),60);
  await screen(b,'9-failure-short',size);
  await b.js('beatHome.click()');await b.js(BREAK);await upload(b,`${OUT}/take-plain.wav`);await b.wait(shown('failure'),60);
  await screen(b,'9-failure',size);
  await b.js('failRetry.click()');await b.wait(shown('result'),60);
  await b.js('beatHome.click()');await b.js("document.querySelector('#setupScreen summary').click()");await b.wait("beatLog.querySelectorAll('p').length>1");
  await screen(b,'10-log',size,{full:true});
}

// Safari on iPhone: getUserMedia is refused unless the audio session allows capture.
const FAKE_SESSION=`(()=>{
  const session={type:'playback'};window.micTypes=[];
  Object.defineProperty(Navigator.prototype,'audioSession',{configurable:true,get:()=>session});
  const real=MediaDevices.prototype.getUserMedia;
  MediaDevices.prototype.getUserMedia=function(constraints){
    micTypes.push(session.type);
    if(session.type!=='play-and-record')return Promise.reject(new DOMException('AudioSession category is not compatible with audio capture.','InvalidStateError'));
    return real.call(this,constraints);
  };
})();`;
async function audioSession(b,url){
  const size=SIZES[393];
  const {identifier}=await b.send('Page.addScriptToEvaluateOnNewDocument',{source:FAKE_SESSION});
  const check=report.audioSession={};
  const starts=async(label,screen)=>{
    await b.js('beatStart.click()');
    const ok=await b.wait(shown(screen),8).then(()=>true,()=>false);
    check[label]=ok?'ok':await b.js('beatError.textContent');gate(ok,`audio session, ${label}: ${check[label]}`);
    return ok;
  };
  for(const [mode,screen] of [['live','live'],['practice','recording']]){
    await open(b,url,size);await b.js(pick(mode));await b.js("beatBpm.value=100");
    await starts(`first start, ${mode}`,screen);
  }
  // Start again after listening to a result.
  await open(b,url,size);await b.js("beatBpm.value=100");await upload(b,`${OUT}/take-plain.wav`);await b.wait(shown('result'),60);
  await b.js('playToggle.click()');await b.wait('!player.paused',10);
  await b.js('beatHome.click()');await b.js(pick('practice'));
  if(await starts('start after listening','recording')){
    await b.sleep(2500);await b.js('beatStop.click()');await b.wait(`${shown('result')}||${shown('failure')}`,60);
    check.afterStop=await b.js('navigator.audioSession.type');gate(check.afterStop==='playback','speaker after recording '+check.afterStop);
    await b.js('beatHome.click()');await starts('second start after a recording','recording');
  }
  // Both microphone openings of the calibration.
  for(const [label,button] of [['calibration','manual'],['calibration reset','reset']]){
    await open(b,url,size);
    await b.js(`(document.querySelector('[data-sheet]').click(),document.querySelector('[data-cal=${button}]').click(),true)`);
    await b.wait('micTypes.length>0',10);await b.sleep(button==='manual'?10000:1500);
    const state=await b.js("({types:micTypes,after:navigator.audioSession.type,status:document.querySelector('[data-cal=status]').textContent})");
    check[label]=state;
    gate(state.types.every(t=>t==='play-and-record')&&!/AudioSession/.test(state.status)&&state.after==='playback',`audio session, ${label}: ${JSON.stringify(state)}`);
  }
  await b.send('Page.removeScriptToEvaluateOnNewDocument',{identifier});
}

async function flows(b,url){
  const real=b.js;b.js=async e=>{try{return await real(e);}catch(error){error.message+=' in '+e.slice(0,200);throw error;}};
  await audioSession(b,url);
  const size=SIZES[393];
  await open(b,url,size);await b.js("localStorage.clear()");await open(b,url,size);
  // Count-in override, on the score take.
  await b.js(PICK_SCORE);await upload(b,`${OUT}/take-score.wav`);await b.wait(shown('result'),60);
  const first=await b.js("({count:beatTest.result.count_in.count,start:beatTest.result.start_time,score:beatTest.result.score,spots:beatTest.result.spots,buttons:!resultCountButtons.hidden})");
  report.score=first;
  gate(first.count===2&&first.buttons&&first.score.state==='aligned'&&first.score.first_bar===1&&first.score.last_bar===16,'score take '+JSON.stringify(first));
  gate(first.spots.length>0&&first.spots[0].bar_start>=8&&first.spots[0].bar_end<=13,'spot bars '+JSON.stringify(first.spots));
  const done=`${shown('result')}&&beatTest.result!==window.before_`;
  const press=async id=>{await b.js(`(window.before_=beatTest.result,${id}.click(),true)`);await b.wait(done,60);await b.sleep(500);};
  await press('countPlayed');
  report.played=await b.js("({count:beatTest.result.count_in.count,start:beatTest.result.start_time,text:resultStart.textContent})");
  gate(report.played.count===0&&report.played.start<first.start-.5,'count-in off '+JSON.stringify(report.played));
  await press('countCounted');
  gate(await b.js('beatTest.result.count_in.count')===2,'count-in on');
  // Correcting the start bar on an aligned result.
  const give=async bar=>{await b.js(`(window.before_=beatTest.result,startBar.value=${bar},startBarForm.querySelector('button').click(),true)`);await b.wait(done,60);await b.sleep(500);
    return b.js("({state:beatTest.result.score.state,first:beatTest.result.score.first_bar,shown:!startBarForm.hidden,inCard:scoreCard.contains(startBarForm),note:startBarNote.textContent})");};
  report.wrongBar=await give(6);gate(report.wrongBar.state==='unmatched'&&report.wrongBar.shown&&!report.wrongBar.inCard,'wrong start bar '+JSON.stringify(report.wrongBar));
  report.rightBar=await give(1);gate(report.rightBar.state==='aligned'&&report.rightBar.first===1&&report.rightBar.inCard,'right start bar '+JSON.stringify(report.rightBar));
  // Listen from a spot, from the chart, play/pause.
  await b.js("spotList.querySelector('button').click()");await b.wait('!player.paused&&player.currentTime>5',15);
  report.listen={from:first.spots[0].start,at:await b.js('player.currentTime')};
  gate(Math.abs(report.listen.at-first.spots[0].start+1)<1.5,'listen from spot '+JSON.stringify(report.listen));
  await b.js('playToggle.click()');await b.wait('player.paused');
  const box=await b.js("(resultChart.scrollIntoView({block:'center'}),JSON.parse(JSON.stringify(resultChart.getBoundingClientRect())))");
  for(const type of ['mousePressed','mouseReleased'])await b.send('Input.dispatchMouseEvent',{type,x:box.x+box.width*.75,y:box.y+box.height/2,button:'left',clickCount:1});
  await b.wait('!player.paused',10);report.listen.chart=await b.js('player.currentTime');
  gate(report.listen.chart>20,'listen from chart '+report.listen.chart);
  // Half and double, then "analyse near the target".
  await press('resultHalf');
  report.half=await b.js("({bpm:beatTest.result.bpm_average,far:!resultFar.hidden,score:beatTest.result.score.state,disabled:resultHalf.disabled})");
  gate(Math.abs(report.half.bpm-50.7)<3&&report.half.far&&report.half.disabled,'half '+JSON.stringify(report.half));
  await b.js('document.querySelector("main").scrollTop=0');await picture(b,'393x852-11-result-half');
  await press('resultNear');
  report.near=await b.js('beatTest.result.bpm_average');gate(Math.abs(report.near-101)<4,'near target '+report.near);
  await press('resultHalf');await press('resultDouble');
  gate(Math.abs(await b.js('beatTest.result.bpm_average')-101)<4,'double');
  // One log entry for the whole take. Reopened with its kept sound, and without once that is gone.
  await b.js('beatHome.click()');await b.wait("beatLog.querySelectorAll('[aria-label$=\"결과 보기\"]').length===1",10);
  // An entry in the older format, as the practice page saves it.
  await b.js(`fetch('/api/practice-log',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({screen:'beat',title:'악보 없이',start_bar:1,end_bar:8,target_bpm:120,ok_ratio:.2,mean_ms:14,hits:90,tempo_start:118,tempo_end:121})}).then(r=>r.status)`);
  await b.js('beatLogReload.click()');await b.sleep(800);
  await b.js("document.querySelector('#setupScreen summary').click()");
  report.log=await b.js('beatLog.innerText');gate(report.log.includes('이전 방식'),'old entry label');
  await b.js("beatLog.querySelector('[aria-label$=\"결과 보기\"]').click()");await b.wait(shown('result'));
  gate(await b.js("!playRow.hidden&&!factorCard.hidden&&!resultSave.hidden&&resultNote.textContent.includes('보관한 소리')"),'reopened result has its sound');
  await b.js("fetch('/api/practice-recordings/'+beatTest.take.recordingId,{method:'DELETE'}).then(()=>beatHome.click())");await b.sleep(800);
  await b.js("beatLog.querySelector('[aria-label$=\"결과 보기\"]').click()");await b.wait(shown('result'));
  gate(await b.js("startBarForm.hidden&&playRow.hidden&&factorCard.hidden&&!spotList.querySelector('button')&&resultNote.textContent.includes('소리는')"),'reopened result has no sound');
  await screen(b,'12-result-reopened',size);
  await b.go(url+'/live.html');await b.wait("liveLog.textContent.includes('박자 점검')",15);
  report.practicePage=await b.js('liveLog.innerText.slice(0,300)');

  // The recording is still there after leaving a result or looking at an old one.
  await open(b,url,size);await b.js("beatBpm.value=100");await upload(b,`${OUT}/take-plain.wav`);await b.wait(shown('result'),60);
  await b.js('beatHome.click()');await b.wait("!lastTake.hidden",10);
  await b.wait("beatLog.querySelector('[aria-label$=\\\"결과 보기\\\"]')",10);
  await b.js("(document.querySelector('#setupScreen summary').click(),beatLog.querySelector('[aria-label$=\\\"결과 보기\\\"]').click(),true)");
  await b.wait(shown('result'));await b.js('beatHome.click()');await b.js('lastAnalyse.click()');await b.wait(`${shown('result')}&&!playRow.hidden`,60);
  report.kept=true;

  // Mic lost, screen hidden and no wake lock, while recording.
  for(const [label,cause,note] of [['mic',"beatTest.session.stream.getAudioTracks()[0].dispatchEvent(new Event('ended'))",'마이크가 끊겨'],
    ['hidden',"(Object.defineProperty(document,'hidden',{configurable:true,get:()=>true}),document.dispatchEvent(new Event('visibilitychange')))",'화면이 가려져']]){
    await open(b,url,size);
    await b.js("(Object.defineProperty(Navigator.prototype,'wakeLock',{configurable:true,get:()=>undefined}),navigator.wakeLock===undefined)");
    await b.js(pick('practice'));await b.js("beatBpm.value=100");await b.js('beatStart.click()');await b.wait(shown('recording'));
    await b.sleep(17000);await b.js(cause);
    await b.wait(shown('result'),60);
    report[label]=await b.js('resultNote.textContent');gate(report[label].includes(note),label+' '+report[label]);
  }
  // Realtime half/double buttons and click with count-in bars.
  await open(b,url,size);await b.js(pick('live'));
  await b.js("beatBpm.value=100;beatClick.checked=true;beatLead.value=1");await b.js('beatStart.click()');await b.wait(shown('live'));
  await b.sleep(10000);
  const before=await b.js('liveBpm.textContent');await b.js('liveHalf.click()');await b.sleep(400);
  const half=await b.js('liveBpm.textContent');await picture(b,'393x852-13-live-half');
  report.liveHalf={before,half,word:await b.js('liveWord.textContent')};
  gate(Math.abs(Number(half)-Number(before)/2)<=2,'live half '+JSON.stringify(report.liveHalf));
  await b.js('beatStop.click()');await b.wait(`${shown('result')}||${shown('failure')}`,60);
  // Pressing start with a target out of range says so and stays.
  await b.js('beatHome.click()');await b.js("beatBpm.value=5;beatStart.click()");await b.sleep(300);
  gate(await b.js("document.body.dataset.screen==='setup'&&!beatError.hidden"),'bad bpm');
}

// Each part has its own job root and practice log.
const root=`${OUT}/server-${part}`;
rmSync(root,{recursive:true,force:true});cpSync(`${OUT}/server/jobs`,`${root}/jobs`,{recursive:true});
try{
  const tree=process.argv[3]??'.';
  const url=await server(PORT,tree,`var/qa/round-b1/server-${part}`);
  // The live view and the flows hear the score take; a hidden-screen check needs playing from the start too.
  const b=await chrome(DEBUG,['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
    `--use-file-for-fake-audio-capture=${OUT}/take-score.wav`]);
  try{
    if(part==='flows')await flows(b,url);else if(part==='session')await audioSession(b,url);else await sizes(b,url,SIZES[part]);
  }catch(e){failures.push(String(e.stack??e));await picture(b,`error-${part}`).catch(()=>{});}
  gate(!b.exceptions.length,'exceptions '+b.exceptions.join(' | '));
  report.exceptions=b.exceptions;
  await b.close();
}finally{await stopAll();}
report.failures=failures;
writeFileSync(`${OUT}/browser-${part}.json`,JSON.stringify(report,null,1));
console.log(failures.length?failures.join('\n'):'PASS');
process.exit(failures.length?1:0);
