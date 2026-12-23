// Own servers and headless Chrome for ROUND-K1 checks; everything started here is stopped here.
import {spawn} from 'node:child_process';
import {mkdirSync,openSync,rmSync} from 'node:fs';
import {resolve} from 'node:path';

export const OUT=resolve('var/qa/round-k1');
const PYTHON='C:/Users/ho270/anaconda3/envs/drumscribe/python.exe';
const CHROME='C:/Program Files/Google/Chrome/Application/chrome.exe';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const children=[];

function start(command,args,cwd,name){
  const log=openSync(resolve(OUT,name+'.log'),'w');
  const child=spawn(command,args,{cwd,stdio:['ignore',log,log],windowsHide:true,
    env:{...process.env,CUDA_VISIBLE_DEVICES:'',PYTHONUTF8:'1',PYTHONDONTWRITEBYTECODE:'1'}});
  children.push(child);console.log(`started ${name} pid ${child.pid}`);
  return child;
}
async function until(fn,seconds=40){
  const end=Date.now()+seconds*1000;
  for(;;){
    try{const v=await fn();if(v)return v;}catch{}
    if(Date.now()>end)throw new Error('timeout '+fn);
    await sleep(60);
  }
}
export async function server(port,tree='.',jobs='var/qa/round-k1/server'){
  const url='http://127.0.0.1:'+port;
  let taken=false;try{await fetch(url+'/health');taken=true;}catch{}
  if(taken)throw new Error('port in use '+port);
  start(PYTHON,['scripts/isolated_server.py','--port',String(port),'--job-root',jobs],resolve(tree),'server-'+port);
  await until(async()=>(await fetch(url+'/health')).ok);
  return url;
}
export async function chrome(port=8849,extra=[]){
  mkdirSync(OUT,{recursive:true});
  const profile=resolve(OUT,'chrome-'+process.pid);
  start(CHROME,['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-sync',
    '--disable-background-networking','--autoplay-policy=no-user-gesture-required','--remote-debugging-port='+port,
    '--user-data-dir='+profile,...extra,'about:blank'],'.','chrome');
  const tab=await until(async()=>(await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t=>t.type==='page'));
  const ws=new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((ok,bad)=>{ws.onopen=ok;ws.onerror=bad;});
  let id=0;const waiting=new Map(),exceptions=[];
  ws.onmessage=e=>{
    const m=JSON.parse(e.data);
    if(m.method==='Runtime.exceptionThrown')exceptions.push(m.params.exceptionDetails.exception?.description??m.params.exceptionDetails.text);
    if(m.method==='Runtime.consoleAPICalled'&&m.params.type==='error')exceptions.push(m.params.args.map(a=>a.value??a.description).join(' '));
    const w=waiting.get(m.id);
    if(w){waiting.delete(m.id);m.error?w.bad(new Error(w.method+': '+m.error.message)):w.ok(m.result);}
  };
  const send=(method,params={})=>new Promise((ok,bad)=>{waiting.set(++id,{ok,bad,method});ws.send(JSON.stringify({id,method,params}));});
  const js=async expression=>{
    const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true,userGesture:true});
    if(r.exceptionDetails)throw new Error(r.exceptionDetails.exception?.description??r.exceptionDetails.text);
    return r.result.value;
  };
  await send('Runtime.enable');await send('Page.enable');await send('DOM.enable');
  return {send,js,exceptions,sleep,
    wait:(expression,seconds)=>until(()=>js(expression),seconds),
    async go(url){
      await send('Page.navigate',{url});
      await until(()=>js(`location.href===${JSON.stringify(new URL(url).href)}&&document.readyState==='complete'`));
    },
    async close(){try{await send('Browser.close');}catch{}ws.close();await sleep(800);try{rmSync(profile,{recursive:true,force:true,maxRetries:5,retryDelay:300});}catch{}}};
}
export async function stopAll(){
  for(const child of children)if(child.exitCode===null)child.kill();
  await sleep(500);
  console.log('stopped pids',children.map(c=>c.pid).join(' '));
}
