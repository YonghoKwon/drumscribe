// The web edition: no server. The few addresses the tempo check asks for are answered in this page,
// from memory, and nothing is written anywhere. Takes the place of frontend/edition.mjs in the build.
import {Said,createEngine,megabytes,weight} from './engine.mjs';
import {createShelf} from './shelf.mjs';
import {readWav} from './wav.mjs';

export const edition={
  keeps:false,
  band:false,
  rechoose:true, // a score may be ready only after the playing
  practiceHint:'',
  get sending(){return waitingText()??'소리를 읽고 있어요';}
};

const MAX_BYTES=128*1024*1024,MAX_SECONDS=600,RATE=44100;
const analyser=createEngine(['base','analysis']),reader=createEngine(['base','score']);
const shelf=createShelf(reader);
const imported=new Map();
const scoreFor=id=>imported.get(id)??shelf.get(id);

// The React client keeps its own list, sharing the same local PDF worker and grading path.
export async function readPdf(file,progress){
  if(file.size>20*1024*1024)throw new Said('PDF는 20MB까지 읽을 수 있어요.');
  if(!(await file.slice(0,1024).text()).includes('%PDF-'))throw new Said('드럼 악보 PDF를 골라 주세요.');
  const data=new Uint8Array(await file.arrayBuffer());
  const answer=await reader.run('read',{data},{note:page=>progress(`${page.page} / ${page.pages}쪽 읽는 중`)});
  if(answer.error)throw new Said(answer.error);
  const id=crypto.randomUUID().replaceAll('-',''),title=file.name.replace(/\.pdf$/i,'').slice(0,160)||'PDF 악보';
  imported.set(id,{...answer,id,title});
  return {id,title,bpm:answer.bpm,bars:answer.measure_count,checks:answer.checks};
}
export function forgetPdf(id){imported.delete(id);}
export function cancelPdf(){reader.cancel();}
export async function drawPdf(id,host){
  const row=imported.get(id);
  if(!row)return;
  const {engraver,parseScore}=await import('./beat-score.mjs');
  const {OpenSheetMusicDisplay}=await engraver();
  if(!host.isConnected)return;
  const view=new OpenSheetMusicDisplay(host,{autoResize:false,backend:'svg',drawTitle:false,drawPartNames:false,drawComposer:false});
  await view.load(parseScore(row.xml));
  if(host.isConnected)view.render();
}
const json=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}});

// ---------------------------------------------------------------- the recording

// How long a file says it is, so that hours of sound are never unpacked. Undefined when it does not say.
function lengthOf(blob){
  return new Promise(resolve=>{
    const player=new Audio(),url=URL.createObjectURL(blob),done=value=>{clearTimeout(timer);player.removeAttribute('src');URL.revokeObjectURL(url);resolve(value);};
    const timer=setTimeout(done,5000);
    player.preload='metadata';player.onloadedmetadata=()=>done(player.duration);player.onerror=()=>done();player.src=url;
  });
}
async function samplesOf(blob){
  if(blob.size>MAX_BYTES)throw new Said('파일이 너무 커요. 128MB까지 분석할 수 있어요.');
  const tooLong=()=>new Said('녹음이 너무 길어요. 10분까지 분석할 수 있어요.');
  const length=await lengthOf(blob);
  if(Number.isFinite(length)&&length>MAX_SECONDS)throw tooLong();
  let sound;
  try{
    const file=await blob.arrayBuffer(),plain=readWav(file,RATE);
    if(plain){if(plain.length>MAX_SECONDS*RATE)throw tooLong();return plain;}
    sound=await new OfflineAudioContext(1,1,RATE).decodeAudioData(file);
  }
  catch(error){
    if(error instanceof Said)throw error;
    if(error instanceof RangeError)throw new Said('메모리가 모자라 소리를 읽지 못했어요. 다른 탭과 앱을 닫고 다시 해 주세요.','memory');
    throw new Said('파일 소리를 읽지 못했어요. 이 브라우저가 모르는 형식이거나 소리가 없는 파일이에요. WAV, MP3, M4A 파일로 해 보세요.');
  }
  if(sound.duration>MAX_SECONDS)throw tooLong();
  const mono=new Float32Array(sound.length),channels=sound.numberOfChannels;
  for(let c=0;c<channels;c++){const from=sound.getChannelData(c);for(let i=0;i<mono.length;i++)mono[i]+=from[i]/channels;}
  return mono;
}

// ---------------------------------------------------------------- one analysis at a time

let run=null;
const loadingText=({sent,all})=>all-sent<1e5?'분석 도구를 준비하고 있어요':`분석 도구를 받고 있어요 (${megabytes(sent)} / ${megabytes(all)}MB)`;
const waitingText=()=>analyser.loading&&!analyser.loading.done?loadingText(analyser.loading):null;
async function analyse(state,form){
  const of=name=>form.get(name),number=name=>of(name)===null?null:Number(of(name));
  const score=of('score_id')?scoreFor(of('score_id')):null;
  try{
    reader.rest(); // its memory is wanted here
    state.waiting=true;await analyser.load();state.waiting=false;
    if(run!==state)return;
    const samples=await samplesOf(of('file'));
    if(run!==state)return;
    state.message=null;
    const options={target:number('target'),beats_per_bar:number('beats_per_bar'),beat_factor:number('beat_factor'),count_in:of('count_in'),
      near_target:of('near_target')==='true',score_id:of('score_id'),start_bar:number('start_bar')};
    state.result=await analyser.run('analyse',{samples,rate:RATE,options,
      chosen:score?JSON.stringify({score:score.score,xml:score.xml,title:score.title,revision:1}):''},{transfer:[samples.buffer]});
    state.status='done';
  }catch(error){
    if(!(error instanceof Said))console.warn(error);
    state.error=error instanceof Said?error.message:'분석하지 못했어요. 다시 해 보세요.';state.status='failed';
  }
}

export async function request(url,options={}){
  const [,,what,id,part]=url.split('/');
  if(what==='practice-scores')return json([...shelf.list(),...Array.from(imported.values(),({id,title,bpm})=>({id,title,bpm,kind:'PDF 악보'}))]);
  if(what==='jobs'){
    const score=scoreFor(id);
    if(!score)return json({},404);
    return part?new Response(score.xml):json({status:'done',revision:1});
  }
  if(what==='beat-check'&&options.method==='POST'){
    const wanted=options.body.get('score_id');
    if(wanted&&!scoreFor(wanted))return json({},404);
    run={id:crypto.randomUUID(),status:'running',stage:'analysing',message:edition.sending,error:null,result:null};
    void analyse(run,options.body);
    return json({status_url:'/api/beat-check/'+run.id,recording_id:null},202);
  }
  if(what==='beat-check'&&run?.id===id){
    const {waiting,...state}=run;
    if(waiting)state.message=waitingText()??state.message;
    return json(state);
  }
  return json({},404);
}

// ---------------------------------------------------------------- the page

export function attach(app){
  shelf.attach(app);
  const box=document.getElementById('toolState'),text=document.getElementById('toolText'),again=document.getElementById('toolAgain');
  const size=megabytes(weight(['base','analysis']));
  const say=(words,failed=false)=>{text.textContent=words;box.hidden=!words;box.dataset.failed=failed;again.hidden=!failed;};
  analyser.onloading=loading=>{if(loading.done)say('');else if(document.body.dataset.screen==='setup')say(`${loadingText(loading)}. 그동안 준비하고 녹음해도 돼요.`);};
  const load=()=>{
    say(`분석 도구를 받고 있어요 (약 ${size}MB). 그동안 준비하고 녹음해도 돼요.`);
    analyser.load().then(()=>say(''),error=>say(`${error.message} 녹음과 저장은 지금도 돼요.`,true));
  };
  again.onclick=load;load();
  // Into the browser's cache now, so that recording starts even if the connection is lost by then.
  for(const name of ['./live-worklet.mjs','./live-engine.mjs','./calibration-worklet.mjs'])fetch(new URL(name,import.meta.url)).catch(()=>{});
  window.beatWeb={analyser,reader,shelf};
}
