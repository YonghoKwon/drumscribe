// The analysis tools (Python and the app's own modules) in a worker, seen from the page.
import {tools} from './tools.mjs';

// An error the player reads as it is. `kind` says what to do about it.
export class Said extends Error{constructor(message,kind='input'){super(message);this.kind=kind;}}
const WHY={
  network:'분석 도구를 받지 못했어요. 인터넷 연결을 확인하고 다시 해 주세요.',
  memory:'메모리가 모자라 멈췄어요. 다른 탭과 앱을 닫고 다시 해 주세요. 녹음이 길면 나눠서 분석해 주세요.',
  died:'분석 도구가 갑자기 멈췄어요. 다시 하면 새로 시작해요.',
  unsupported:'이 브라우저에서는 분석할 수 없어요. 최신 Safari(16.4 이상), Chrome, Edge, Firefox에서 열어 주세요.',
  internal:'분석하지 못했어요. 다시 해도 안 되면 다른 파일로 해 보세요.',
  cancelled:'그만뒀어요.'
};
const failure=(kind,detail)=>{if(detail)console.warn(kind,detail);return new Said(WHY[kind]??WHY.internal,kind);};
export const megabytes=bytes=>Math.max(1,Math.round(bytes/1e6));
// What a set of tools weighs on the way here.
export const weight=sets=>sets.flatMap(set=>tools.sets[set]).reduce((sum,name)=>sum+tools.files[name].sent,0);

function moduleWorkers(){
  let asked=false;
  const probe=URL.createObjectURL(new Blob([''],{type:'text/javascript'}));
  try{new Worker(probe,{get type(){asked=true;return 'module';}}).terminate();}catch{}
  finally{URL.revokeObjectURL(probe);}
  return asked;
}
const supported=typeof WebAssembly==='object'&&typeof Worker==='function'&&typeof ReadableStream==='function';

// One worker, started when it is first needed and again after it was stopped or fell over.
export function createEngine(sets){
  let worker=null,ready=null,waiting=new Map(),next=0,listener=()=>{},loading=null;

  function stop(error){
    const old=waiting;
    worker?.terminate();worker=null;ready=null;loading=null;waiting=new Map();
    for(const job of old.values())job.no(error);
  }
  function start(guarded=true){
    const address=new URL('./worker.mjs',import.meta.url).href;
    // A worker made from a blob is held to this page's content security policy, one loaded by address is not:
    // that needs a response header GitHub Pages cannot send. The worker itself refuses other hosts either way.
    const blob=guarded?URL.createObjectURL(new Blob([`import ${JSON.stringify(address)};`],{type:'text/javascript'})):null;
    const made=new Worker(blob??address,{type:'module'});
    worker=made;
    let met=false;
    made.onmessage=({data})=>{
      if(worker!==made)return;
      if(data.hello){met=true;if(blob)URL.revokeObjectURL(blob);watch(made,data.hello);return;}
      if(data.loading){loading=data.loading;listener(data.loading);return;}
      const job=waiting.get(data.id);if(!job)return;
      if(data.note){job.note?.(data.note);return;}
      waiting.delete(data.id);
      if(!data.error){job.ok(data.value);return;}
      const error=failure(data.error,data.detail);
      job.no(error);
      // Only an ordinary refusal leaves Python fit for the next job.
      if(data.error!=='internal')stop(error);
    };
    made.onerror=event=>{
      event.preventDefault?.();
      if(worker!==made)return;
      if(!met&&guarded&&navigator.onLine!==false){
        // Loading comes before every other job, so there is nothing to lose yet.
        made.terminate();start(false);
        for(const [id,job] of waiting)worker.postMessage({id,...job.message});
        return;
      }
      stop(failure(met?'died':'network',event.message));
    };
  }
  // A worker the system kills says nothing. It holds a lock as long as it lives, so getting the lock means it is gone.
  function watch(made,name){
    navigator.locks?.request(name,()=>{if(worker===made)stop(failure('died'));}).catch(()=>{});
  }
  function send(message,{transfer=[],note}={}){
    if(!supported||!moduleWorkers())return Promise.reject(failure('unsupported'));
    if(!worker)start();
    return new Promise((ok,no)=>{
      const id=++next;
      waiting.set(id,{ok,no,note,message,transfer});
      worker.postMessage({id,...message},transfer);
    });
  }
  return {
    // Resolves when everything in `sets` is in place; asking again after a failure starts over.
    load(){return ready??=send({job:'load',sets}).catch(error=>{ready=null;throw error;});},
    async run(job,data,{transfer,note}={}){await this.load();return send({job,...data},{transfer,note});},
    set onloading(fn){listener=fn;},
    get loading(){return loading;},
    get busy(){return waiting.size>0;},
    cancel(){stop(failure('cancelled'));},
    rest(){if(worker&&!waiting.size)stop();}
  };
}
