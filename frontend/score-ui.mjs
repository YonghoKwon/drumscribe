// Requests, questions and small helpers shared by 내 악보 and the review screen.
export const $=id=>document.getElementById(id);
export function el(tag,props={},...children){
  const {data,aria,...rest}=props,node=Object.assign(document.createElement(tag),rest);
  for(const [k,v] of Object.entries(data??{}))node.dataset[k]=v;
  for(const [k,v] of Object.entries(aria??{}))node.setAttribute('aria-'+k,v);
  node.append(...children.filter(c=>c!=null&&c!==false));
  return node;
}

export class RequestError extends Error{
  constructor(message,status,detail){super(message);this.status=status;this.code=detail?.code;this.detail=detail;}
  get offline(){return this.status===0||[502,503,504].includes(this.status);}
}
const KOREAN=/[가-힣]/;
export async function request(url,data,options={}){
  let response,body=null;
  try{
    response=await fetch(url,{cache:'no-store',...(data===undefined?{}:data instanceof FormData?{method:'POST',body:data}:
      {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}),...options});
    body=await response.json();
  }catch(error){
    if(!response)throw new RequestError('연결이 끊겼어요',0);
  }
  if(response.ok&&body!==null)return body;
  const detail=body?.detail,text=typeof detail==='string'?detail:detail?.message;
  const status=response.ok?0:response.status;
  const fallback={0:'연결이 끊겼어요',404:'악보를 찾을 수 없어요',413:'파일이 너무 커요. PDF는 20MB까지 올릴 수 있어요',422:'입력값을 확인해 주세요'}[status]??'잠시 뒤에 다시 시도해 주세요';
  throw new RequestError(text&&KOREAN.test(text)?text:fallback,status,detail);
}

// One in-page question at a time. Closing it any other way answers null.
let settle=null;
export function ask({title,lines=[],choices,danger}){
  const sheet=$('askSheet');
  settle?.(null);
  if(sheet.open)sheet.close();
  $('askTitle').textContent=title;
  $('askBody').replaceChildren(...lines.map(line=>typeof line==='string'?el('p',{textContent:line}):line));
  return new Promise(resolve=>{
    const finish=value=>{if(settle!==finish)return;settle=null;sheet.onclose=null;if(sheet.open)sheet.close();resolve(value);};
    settle=finish;
    $('askActions').replaceChildren(...choices.map(([value,label],i)=>
      el('button',{type:'button',className:'btn'+(i===0?danger?' danger':' primary':''),textContent:label,data:{choice:String(value)},onclick:()=>finish(value)})));
    // The close event of the previous question arrives late, when this one is already open.
    sheet.onclose=()=>{if(!sheet.open)finish(null);};
    sheet.showModal();
    (danger?$('askActions').lastElementChild:$('askActions').firstElementChild).focus();
  });
}
export function closeSheets(){
  for(const sheet of document.querySelectorAll('dialog[open]'))sheet.close();
}

const day=date=>new Date(date.getFullYear(),date.getMonth(),date.getDate()).getTime();
export function dayText(iso,now=new Date()){
  const date=new Date(iso);if(Number.isNaN(date.getTime()))return '';
  const ago=Math.round((day(now)-day(date))/864e5);
  if(ago===0)return '오늘';if(ago===1)return '어제';
  return `${date.getFullYear()===now.getFullYear()?'':date.getFullYear()+'년 '}${date.getMonth()+1}월 ${date.getDate()}일`;
}
export function timeText(iso){
  const date=new Date(iso);
  return Number.isNaN(date.getTime())?'날짜 모름':`${dayText(iso)} ${String(date.getHours()).padStart(2,'0')}:${String(date.getMinutes()).padStart(2,'0')}`;
}

// The same dialogs open from the list and from the review screen.
export async function renameScore(row){
  const input=$('renameInput'),sheet=$('renameSheet');
  input.value=row.title;$('renameError').hidden=true;
  return new Promise(resolve=>{
    let result=null;
    $('renameForm').onsubmit=async event=>{
      event.preventDefault();
      const length=[...input.value.trim()].length;
      const problem=!length?'이름을 넣어 주세요':length>160?`이름은 160자까지 쓸 수 있어요. 지금 ${length}자예요`:'';
      try{
        if(problem)throw new Error(problem);
        result=(await request(`/api/${row.kind==='pdf'?'scores':'jobs'}/${row.id}/rename`,{title:input.value})).title;
        sheet.close();
      }catch(error){$('renameError').textContent=error.message;$('renameError').hidden=false;input.focus();}
    };
    sheet.onclose=()=>resolve(result);
    sheet.showModal();input.select();
  });
}
export async function removeScore(row){
  const pdf=row.kind==='pdf',versions=row.versions?`, 확정한 버전 ${row.versions}개`:'';
  const answer=await ask({title:`‘${row.title}’ 악보를 지울까요?`,danger:true,choices:[['delete','지우기'],[null,'취소']],lines:[
    pdf?`PDF 원본과 고친 내용${versions}, 녹음으로 점검한 자세한 결과가 모두 지워져요. 되돌릴 수 없어요.`:'이 채보 결과와 녹음으로 점검한 자세한 결과가 지워져요. 되돌릴 수 없어요.',
    '연습 기록의 날짜와 수치는 남아요.']});
  if(answer!=='delete')return false;
  await request(`/api/${pdf?'scores':'jobs'}/${row.id}/delete`,{});
  return true;
}
export async function showVersions(row,{open=href=>location.assign(href),changed=()=>{}}={}){
  const list=$('versionList'),sheet=$('versionSheet');
  const draw=async()=>{
    const rows=await request(`/api/scores/${row.id}/versions`);
    if(!rows.length){list.replaceChildren(el('p',{className:'sc-hint',textContent:'아직 확정한 버전이 없어요.'}));return;}
    list.replaceChildren(...rows.map((v,i)=>{
      const when=timeText(v.confirmed_at);
      return el('div',{className:'sc-version'},
        el('p',{},el('strong',{textContent:`${when} 확정`}),el('span',{textContent:`${v.measure_count??'?'}마디${v.bpm?` · ${Number(v.bpm.toFixed(1))} BPM`:''}${i===0&&v.current?' · 지금 연습하는 버전':''}`})),
        el('button',{type:'button',className:'btn',textContent:'연습',aria:{label:`${when}에 확정한 버전으로 연습`},onclick:()=>open(`/live.html?job=${v.job_id}`)}),
        el('button',{type:'button',className:'btn quiet',textContent:'지우기',aria:{label:`${when}에 확정한 버전 지우기`},onclick:async()=>{
          const answer=await ask({title:'이 버전만 지울까요?',danger:true,choices:[['delete','이 버전 지우기'],[null,'취소']],
            lines:[`${when}에 확정한 버전과 그 버전으로 점검한 자세한 결과가 지워져요. 다른 버전과 악보, 연습 기록의 수치는 남아요.`]});
          if(answer!=='delete')return;
          try{await request(`/api/scores/${row.id}/versions/${v.job_id}/delete`,{});await draw();changed();}
          catch(error){await ask({title:'지우지 못했어요',lines:[error.message],choices:[[null,'닫기']]});}
        }}));
    }));
  };
  await draw();sheet.showModal();
}
