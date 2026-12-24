// 내 악보: one card per score, whatever it was made from.
import {$,ask,closeSheets,dayText,el,removeScore,renameScore,request,showVersions} from './score-ui.mjs?v=round-ux4';

let rows=[],uploads=[],openReview=null,timer=null,openWhenReady=null,visible=false,loaded=false,generation=0;
const cards=new Map(),SEARCH_FROM=10;

function notice(text){$('libraryNotice').textContent=text;$('libraryNotice').hidden=!text;}
function failure(text){$('libraryError').textContent=text;$('libraryError').hidden=!text;}

function status(row){
  if(row.status==='reading')return ['reading',row.kind==='pdf'?'읽는 중':'만드는 중'];
  if(row.status==='review')return ['review',row.review_count?`${row.review_count}마디 확인 필요`:'악기 확인 필요'];
  return {changed:['changed','확정 뒤 고침'],failed:['failed',row.kind==='pdf'?'읽기 실패':'만들기 실패']}[row.status]??['ready','연습 가능'];
}
function meta(row){
  return [row.kind==='pdf'?'PDF':'녹음에서 만듦',row.measure_count&&`${row.measure_count}마디`,row.bpm&&row.measure_count&&`${Number(row.bpm.toFixed(1))} BPM`].filter(Boolean).join(' · ');
}
function detail(row){
  if(row.status==='reading')return row.progress>5?(row.kind==='pdf'?'PDF에서 음표를 읽고 있어요':'녹음에서 악보를 만들고 있어요'):'앞선 작업이 끝나면 시작해요';
  if(row.status==='failed')return reason(row);
  if(row.status==='changed')return '연습은 마지막에 확정한 악보로 해요';
  return '';
}
function reason(row){
  const text=String(row.error??'').trim();
  if(/[가-힣]/.test(text)&&!/^[A-Za-z]*Error/.test(text))return text.replace(/([^.!?])$/,'$1.');
  if(/restarted/i.test(text))return '서버가 다시 시작돼서 끝내지 못했어요.';
  if(/not accepted/i.test(text))return '파일이 끝까지 올라오지 않았어요.';
  return row.kind==='pdf'?'이 PDF를 읽지 못했어요. 다른 PDF라면 될 수 있어요.':'이 녹음으로 악보를 만들지 못했어요.';
}
function practiceText(last){
  if(!last)return '';
  return last.ok_ratio==null?`${dayText(last.date)} 연습 · 비율은 판단하기 어려웠어요`:`${dayText(last.date)} 연습 · 맞은 비율 ${Math.floor(last.ok_ratio*100+1e-9)}%`;
}

async function practise(row){
  let job=row.job_id;
  if(!job)job=(await request(`/api/scores/${row.id}/confirm`,{revision:row.revision})).practice_job_id;
  location.assign(`/live.html?job=${job}`);
}
async function retry(row){
  if(!row.retry){row.kind==='pdf'?$('pdfFile').click():location.assign('/');return;}
  await request(`/api/${row.kind==='pdf'?'scores':'jobs'}/${row.id}/retry`,{});
  if(row.kind==='pdf')openWhenReady=row.id;
  await refresh();
}
function mainAction(row){
  if(row.status==='reading')return null;
  if(row.status==='failed')return ['다시 시도',()=>retry(row)];
  if(row.status==='review')return ['이어서 확인',()=>openReview(row.id)];
  return ['연습',()=>practise(row)];
}

function run(fn){
  return async()=>{
    failure('');
    try{await fn();}
    catch(error){
      failure(error.offline?'연결이 끊겨서 하지 못했어요. 잠시 뒤에 다시 눌러 주세요.':error.message);
      if(!error.offline)await refresh();
    }
  };
}
function menu(row){
  const item=(label,fn)=>el('button',{type:'button',className:'sc-item',textContent:label,onclick:()=>{$('scoreMenu').close();void run(fn)();}});
  const pdf=row.kind==='pdf',usable=!['reading','failed'].includes(row.status);
  $('scoreMenuTitle').textContent=row.title;
  $('scoreMenuItems').replaceChildren(...[
    pdf&&usable&&item(row.status==='changed'?'고친 내용 보고 확정하기':'원본과 대조',()=>openReview(row.id)),
    !pdf&&usable&&el('a',{className:'sc-item',href:`/index.html?job=${row.id}`,textContent:'채보 결과 보기'}),
    item('이름 바꾸기',async()=>{if(await renameScore(row)!=null)await refresh();}),
    pdf&&row.versions>0&&item(`이전 버전 (${row.versions}개)`,()=>showVersions(row,{changed:refresh})),
    row.job_id&&el('a',{className:'sc-item',href:`/api/jobs/${row.job_id}/midi`,download:'',textContent:'MIDI 파일 받기'}),
    item('지우기',async()=>{if(await removeScore(row)){notice(`‘${row.title}’ 악보를 지웠어요.`);await refresh();}})
  ].filter(Boolean));
  $('scoreMenu').showModal();
}

function card(row,first){
  const [tone,label]=status(row),action=mainAction(row),text=detail(row),practice=practiceText(row.last_practice);
  const more=row.status!=='reading'&&el('button',{type:'button',className:'btn sc-more',textContent:'···',aria:{label:`${row.title} 더 보기`},data:{act:'more'},onclick:()=>menu(row)});
  return el('li',{className:'sc-card',data:{id:row.id,status:row.status}},
    el('div',{className:'sc-card-head'},el('h2',{textContent:row.title,title:row.title}),el('span',{className:'sc-chip',data:{tone},textContent:label})),
    el('p',{className:'sc-meta',textContent:meta(row)}),
    practice&&el('p',{className:'sc-meta sc-practice',textContent:practice}),
    text&&el('p',{className:'sc-detail',data:{tone},textContent:text}),
    row.status==='reading'&&el('progress',{max:100,value:Math.max(5,row.progress??5),aria:{label:`${row.title} ${label}`}}),
    (action||more)&&el('div',{className:'sc-card-actions'},
      action&&el('button',{type:'button',className:'btn sc-main'+(first&&action[0]==='연습'?' ink':''),textContent:action[0],aria:{label:`${row.title} ${action[0]}`},data:{act:'main'},onclick:run(action[1])}),more));
}
function uploadCard(entry){
  return el('li',{className:'sc-card',data:{status:'upload'}},
    el('div',{className:'sc-card-head'},el('h2',{textContent:entry.file.name}),el('span',{className:'sc-chip',data:{tone:entry.cut?'review':'reading'},textContent:entry.cut?'연결 끊김':'올리는 중'})),
    el('p',{className:'sc-detail',textContent:entry.cut?entry.checked?'PDF가 아직 올라가지 않았어요. 다시 보내 주세요.':'PDF가 다 올라갔는지 아직 몰라요. 연결되면 먼저 확인할게요.':'곧 읽기 시작해요'}),
    entry.cut&&el('div',{className:'sc-card-actions'},
      el('button',{type:'button',className:'btn sc-main',textContent:'다시 보내기',onclick:()=>void send(entry)}),
      el('button',{type:'button',className:'btn',textContent:'그만두기',onclick:()=>{uploads=uploads.filter(u=>u!==entry);draw();}})));
}

const plain=text=>text.normalize('NFC').toLocaleLowerCase('ko').replace(/\s+/g,'');
function draw(){
  const list=$('scoreList'),query=plain($('scoreSearch').value),many=rows.length>=SEARCH_FROM;
  $('searchBox').hidden=!many;
  const shown=many&&query?rows.filter(r=>plain(r.title).includes(query)):rows;
  const wanted=uploads.map(uploadCard),live=new Set();
  shown.forEach((row,i)=>{
    const first=i===0&&!query,key=JSON.stringify([row,first,dayText(new Date())]);
    let kept=cards.get(row.id);
    if(kept?.key!==key){
      const act=kept?.node.contains(document.activeElement)?document.activeElement.dataset.act:null;
      kept={key,node:card(row,first),act};cards.set(row.id,kept);
    }
    wanted.push(kept.node);live.add(row.id);
  });
  for(const id of cards.keys())if(!rows.some(r=>r.id===id))cards.delete(id);
  if(wanted.length!==list.children.length||wanted.some((node,i)=>list.children[i]!==node))list.replaceChildren(...wanted);
  for(const id of live){const kept=cards.get(id);if(kept.act){kept.node.querySelector(`[data-act=${kept.act}]`)?.focus();kept.act=null;}}
  const empty=loaded&&!rows.length&&!uploads.length;
  $('libraryEmpty').hidden=!empty;$('importButton').hidden=empty;
  $('searchEmpty').hidden=!(many&&query&&!shown.length);
}

export async function refresh(){
  const mine=++generation;
  clearTimeout(timer);
  try{
    const next=await request('/api/library');
    if(mine!==generation)return;
    rows=next;loaded=true;
    if($('libraryNotice').dataset.offline){delete $('libraryNotice').dataset.offline;notice('');}
    settleUploads();
  }catch{
    if(mine!==generation)return;
    $('libraryNotice').dataset.offline='1';
    notice('연결이 끊겼어요. 다시 이어지면 계속 보여 드릴게요.');
  }
  draw();
  const ready=rows.find(r=>r.id===openWhenReady);
  if(ready&&ready.status!=='reading'){
    openWhenReady=null;
    if(visible&&['ready','review'].includes(ready.status)&&!document.querySelector('dialog[open]')&&!uploads.length){await openReview(ready.id);return;}
  }
  if(visible&&(rows.some(r=>r.status==='reading')||uploads.length||$('libraryNotice').dataset.offline))timer=setTimeout(refresh,900);
}
// The answer to an upload can be lost although the server took the file.
function settleUploads(){
  for(const entry of uploads.filter(u=>u.cut)){
    const arrived=rows.find(r=>r.kind==='pdf'&&r.title===entry.file.name&&!entry.known.has(r.id));
    if(arrived&&arrived.status!=='failed'){uploads=uploads.filter(u=>u!==entry);openWhenReady=arrived.id;}
    else entry.checked=true;
  }
}
async function send(entry){
  entry.cut=entry.checked=false;entry.known??=new Set(rows.map(r=>r.id));
  if(!uploads.includes(entry))uploads.unshift(entry);
  draw();
  const form=new FormData();form.append('file',entry.file);
  try{
    const started=await request('/api/scores',form);
    uploads=uploads.filter(u=>u!==entry);openWhenReady=started.id;
  }catch(error){
    if(error.offline)entry.cut=true;
    else{uploads=uploads.filter(u=>u!==entry);failure(`‘${entry.file.name}’ 파일을 읽지 못했어요. ${error.message}`);}
  }
  await refresh();
}
export function importFile(file){
  failure('');notice('');
  if(!file)return;
  if(!/\.pdf$/i.test(file.name)){failure('PDF 파일만 가져올 수 있어요.');return;}
  if(file.size>20*1024*1024){failure('PDF는 20MB까지 올릴 수 있어요.');return;}
  void send({file});
}

export function showLibrary(message=''){
  visible=true;openWhenReady=null;$('libraryView').hidden=false;document.title='내 악보 · drumscribe';
  if(message)failure(message);
  return refresh();
}
export function hideLibrary(){visible=false;clearTimeout(timer);generation++;$('libraryView').hidden=true;failure('');notice('');}
export function startLibrary(open){
  openReview=open;
  for(const id of ['importButton','emptyImport'])$(id).onclick=()=>$('pdfFile').click();
  $('pdfFile').onchange=()=>{const file=$('pdfFile').files[0];$('pdfFile').value='';importFile(file);};
  $('scoreSearch').oninput=draw;
  const view=$('libraryView');let depth=0;
  const files=event=>[...event.dataTransfer?.types??[]].includes('Files');
  const over=on=>view.classList.toggle('over',on);
  addEventListener('dragenter',e=>{if(files(e)&&visible){e.preventDefault();depth++;over(true);}});
  addEventListener('dragleave',e=>{if(files(e)&&visible&&--depth<=0){depth=0;over(false);}});
  addEventListener('dragover',e=>{if(files(e))e.preventDefault();});
  addEventListener('drop',e=>{if(!files(e))return;e.preventDefault();depth=0;over(false);if(visible){closeSheets();importFile(e.dataTransfer.files[0]);}});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&visible)void refresh();});
  addEventListener('pageshow',event=>{if(event.persisted&&visible)void refresh();});
  addEventListener('online',()=>{if(visible)void refresh();});
  addEventListener('beforeunload',event=>{if(uploads.length)event.preventDefault();});
}
