const KEY='drumscribe.practiceResults';
const ID=/^[a-f0-9]{32}$/;
const TEMPORARY=new Set([502,503,504]);

export const practicePath=(job,id)=>`/api/jobs/${job}/practice/${id}`;
export const resultAddress=(job,id)=>`/live.html?job=${job}&practice=${id}`;
export const newPracticeId=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),
  byte=>byte.toString(16).padStart(2,'0')).join('');

export function recentPractices(){
  try{
    const entries=JSON.parse(localStorage.getItem(KEY)||'[]');
    return entries.filter(row=>row&&ID.test(row.job)&&ID.test(row.id)).slice(0,3);
  }catch{return [];}
}

export function rememberPractice(entry,moveToFront=true){
  const recent=recentPractices();
  const rest=recent.filter(row=>row.job!==entry.job||row.id!==entry.id);
  const index=recent.findIndex(row=>row.job===entry.job&&row.id===entry.id);
  rest.splice(moveToFront||index<0?0:index,0,entry);
  try{localStorage.setItem(KEY,JSON.stringify(rest.slice(0,3)));}catch{}
}

export class PracticeRequestError extends Error{
  constructor(message,status){
    super(message);
    this.status=status;
    this.temporary=status===0||TEMPORARY.has(status);
  }
}

export async function practiceRequest(url,options={},timeout=12000){
  const {signal,...init}=options;
  const controller=new AbortController();
  const cancel=()=>controller.abort(signal.reason);
  signal?.throwIfAborted();
  signal?.addEventListener('abort',cancel,{once:true});
  const timer=setTimeout(()=>controller.abort(),timeout);
  try{
    const response=await fetch(url,{cache:'no-store',...init,signal:controller.signal});
    const data=await response.json().catch(()=>null);
    if(!response.ok||!data)throw new PracticeRequestError(
      typeof data?.detail==='string'?data.detail:'응답을 받지 못했어요',response.ok?0:response.status);
    return data;
  }catch(error){
    signal?.throwIfAborted();
    if(error instanceof PracticeRequestError)throw error;
    throw new PracticeRequestError('응답을 받지 못했어요',0);
  }finally{
    clearTimeout(timer);
    signal?.removeEventListener('abort',cancel);
  }
}

export async function receivePractice(take){
  const {job,id,file,options,metadata}=take;
  const url=practicePath(job,id);
  // Check a previous attempt before transmitting the file again.
  if(take.attempted){
    try{
      const existing=await practiceRequest(url);
      if(existing.status==='failed'&&existing.stage==='uploading'){
        take.id=newPracticeId();
        take.attempted=false;
      }else return {id,status_url:url};
    }catch(error){
      if(error.status!==404)throw error;
    }
  }
  const data=new FormData();
  data.append('file',file);
  data.append('request_id',take.id);
  data.append('log',JSON.stringify(metadata));
  for(const [key,value] of Object.entries(options))if(value!=null)data.append(key,value);
  take.attempted=true;
  try{return await practiceRequest(`/api/jobs/${job}/practice`,{method:'POST',body:data},120000);}
  catch(error){
    if(!error.temporary)throw error;
    // A lost response can be the only thing that failed.
    try{
      const accepted=await practiceRequest(practicePath(job,take.id));
      if(accepted.status!=='failed'||accepted.stage!=='uploading'){
        return {id:take.id,status_url:practicePath(job,take.id)};
      }
    }catch{}
    throw error;
  }
}

export const stages={
  uploading:'녹음을 받고 있어요',queued:'앞선 분석이 끝나기를 기다리고 있어요',
  decoding:'녹음을 읽고 있어요',transcribing:'연주에서 타격을 찾고 있어요',comparing:'악보와 맞춰 보고 있어요'
};

const refusals={
  404:'악보가 지워져서 점검할 수 없어요.',
  413:'녹음이 너무 커요. 더 짧게 녹음해 주세요.',
  415:'이 형식의 녹음은 읽을 수 없어요.',
  429:'앞선 분석이 많아서 지금은 받을 수 없어요. 잠시 뒤 다시 보내 주세요.'
};
export const scoreChanged=error=>error.status===409&&error.message.includes('악보');
export function uploadError(error){
  if(scoreChanged(error))return '악보가 바뀌었어요. 다시 불러와 주세요';
  if(error.status===409)return '녹음이 끝까지 전송되지 않았어요. 다시 보내 주세요.';
  if(error.temporary)return '녹음을 보내지 못했어요. 녹음은 이 화면에 남아 있어요.';
  return refusals[error.status]??(/[가-힣]/.test(error.message)?error.message:'녹음을 보내지 못했어요.');
}

export function analysisError(message){
  if(/not accepted/i.test(message||''))return '녹음이 끝까지 전송되지 않았어요. 녹음이 남아 있으면 다시 보내 주세요.';
  if(/too few|not enough|matching hits/i.test(message||'')){
    return '악보와 맞는 타격을 충분히 찾지 못했어요. 같은 곡인지, 드럼 소리가 작게 녹음됐는지 확인해 주세요.';
  }
  if(/decode|invalid data|audio/i.test(message||''))return '녹음의 소리를 읽지 못했어요. 녹음을 다시 확인해 주세요.';
  if(/restart/i.test(message||''))return '분석이 중단됐어요. 녹음이 남아 있으면 다시 시도해 주세요.';
  return '연주를 분석하는 중 문제가 생겼어요.';
}

export async function pollPractice(url,{signal,update,wait=ms=>new Promise(resolve=>setTimeout(resolve,ms)),now=Date.now}){
  let delay=500,disconnected=null;
  for(;;){
    signal?.throwIfAborted();
    try{
      const state=await practiceRequest(url,{signal});
      disconnected=null;
      delay=500;
      if(state.status==='done'||state.status==='failed')return state;
      update({message:stages[state.stage]||'연주를 점검하고 있어요'});
    }catch(error){
      if(!error.temporary)throw error;
      disconnected??=now();
      const manual=now()-disconnected>=300000;
      update({message:'다시 연결하고 있어요',manual});
      delay=Math.min(10000,delay*2);
    }
    await wait(delay);
  }
}
