// Runs web/job.py and the app's Python in Pyodide. Nothing here talks to any host but this site's own.
import {tools} from './tools.mjs';

const HERE=new URL('./',import.meta.url),TOOLS=new URL(tools.folder+'/',HERE);
let python=null,job=null,placed=new Set(),counting=null;

// Python does not always outlive being refused memory, so that it was is noted here.
let starved=false;
const grow=WebAssembly.Memory.prototype.grow;
WebAssembly.Memory.prototype.grow=function(pages){try{return grow.call(this,pages);}catch(error){starved=true;throw error;}};

// Counts what arrives, and holds back anything meant for another host.
const get=self.fetch.bind(self);
self.fetch=async(input,options)=>{
  const url=new URL(input?.url??input,HERE);
  if(url.origin!==HERE.origin)throw new TypeError('blocked '+url.origin);
  const load=counting;
  let response;
  try{response=await limited(get(url,options));}catch(error){throw lose(error,load);}
  if(!response.ok)throw lose(new Error(`${response.status} ${url.pathname}`),load);
  const name=url.pathname.split('/').at(-1);
  if(!load||!response.body)return response;
  const reader=response.body.getReader();
  return new Response(new ReadableStream({
    async pull(stream){
      let part;
      try{part=await limited(reader.read());}catch(error){stream.error(lose(error,load));return;}
      if(part.done){stream.close();return;}
      arrived(name,part.value.length);stream.enqueue(part.value);
    },
    cancel(reason){return reader.cancel(reason);}
  }),{status:response.status,headers:response.headers});
};
// Python's loader hides why it stopped, or never says so: a download that breaks off ends the loading here.
function lose(error,load){error.kind='network';load?.lose(error);return error;}
// Nothing at all for a minute is a lost connection too.
function limited(wait){
  let timer;
  return Promise.race([wait,new Promise((_,no)=>{timer=setTimeout(()=>no(new Error('no answer')),60000);})]).finally(()=>clearTimeout(timer));
}
function arrived(name,bytes){
  if(!counting||!(name in counting.got))return;
  counting.got[name]=Math.min(tools.files[name].bytes,counting.got[name]+bytes);
  const now=performance.now();
  if(now-counting.told>150||bytes===0){counting.told=now;tell();}
}
function tell(done=false){
  if(!counting)return;
  // In transferred bytes, as far as each file has come.
  let sent=0,all=0;
  for(const [name,got] of Object.entries(counting.got)){const file=tools.files[name];all+=file.sent;sent+=file.sent*(done?1:got/file.bytes);}
  postMessage({loading:{sent,all,done}});
}

const fetched=name=>fetch(new URL(name,TOOLS),{integrity:tools.files[name].integrity});
async function load(sets){
  sets=sets.filter(set=>!placed.has(set));if(!sets.length)return;
  const lost=new Promise((_,no)=>{counting={got:Object.fromEntries(sets.flatMap(set=>tools.sets[set]).map(name=>[name,0])),told:0,lose:no};});
  tell();
  try{await Promise.race([place(sets),lost]);tell(true);}
  finally{counting=null;}
}
async function place(sets){
  if(!python){
    const {loadPyodide}=await import(new URL('pyodide.mjs',TOOLS).href).catch(error=>{throw Object.assign(error,{kind:'network'});});
    const app=fetched('app.zip').then(response=>response.arrayBuffer());app.catch(()=>{});
    python=await loadPyodide({indexURL:TOOLS.href,packageBaseUrl:TOOLS.href,lockFileContents:JSON.stringify(tools.lock),stdout(){},stderr:text=>console.debug(text)});
    python.unpackArchive(await app,'zip',{extractDir:'/app'});
    python.runPython("import sys;sys.path.insert(0,'/app')");
    job=python.pyimport('job');
    placed.add('base');
  }
  const packages=sets.flatMap(set=>tools.packages[set]??[]);
  if(packages.length){
    let trouble=null;
    await python.loadPackage(packages,{messageCallback(){},errorCallback(text){trouble=text;}});
    const missing=packages.filter(name=>!(name in python.loadedPackages));
    if(missing.length)throw Object.assign(new Error(trouble??missing.join()),{kind:'network'});
  }
  for(const set of sets)placed.add(set);
  // Imported now, so the first job does not wait for it.
  if(sets.includes('analysis'))python.runPython('from backend.app.practice import take');
}

function kindOf(error){
  const text=`${error?.name} ${error?.type??''} ${error?.message??error}`;
  if(error?.kind)return error.kind;
  if(starved||/MemoryError|out of memory|allocation failed|WebAssembly\.Memory|could not allocate/i.test(text))return 'memory';
  if(error?.name==='PythonError')return 'internal';
  if(/CompileError|LinkError/.test(text))return 'unsupported';
  return python?'died':'network';
}

const jobs={
  load:({sets})=>load(sets),
  async read({data},note){
    const progress=(page,pages)=>note({page,pages});
    for(;;){
      const answer=JSON.parse(job.read_score(data,progress));
      if(!answer.needs)return answer;
      await load(answer.needs);
    }
  },
  analyse({samples,rate,options,chosen}){
    const copied=()=>{samples.buffer.transfer?.(0);}; // a phone has no room for them twice
    return JSON.parse(job.analyse(samples,rate,JSON.stringify(options),chosen,copied));
  },
  // How much this worker holds, for the measurements.
  size(){return python._module.HEAPU8.length;}
};
let queue=Promise.resolve();
self.onmessage=({data:{id,job:name,...rest}})=>{
  queue=queue.then(async()=>{
    try{postMessage({id,value:await jobs[name](rest,note=>postMessage({id,note}))});}
    catch(error){postMessage({id,error:kindOf(error),detail:String(error?.message??error).slice(-600)});}
  });
};

const name=`drumscribe-worker-${Math.random().toString(36).slice(2)}`;
if(navigator.locks)navigator.locks.request(name,()=>{postMessage({hello:name});return new Promise(()=>{});});
else postMessage({hello:name});
