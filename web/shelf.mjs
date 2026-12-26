// The scores put in for this visit: read in a worker, held in memory, gone when the page is left.
import {createScoreView,engraver,parseScore} from './beat-score.mjs';
import {megabytes} from './engine.mjs';

const MAX_BYTES=20*1024*1024,SLOW=20; // seconds until the page says that some PDFs take minutes
const STATES={check:['?','확인이 필요해요'],read:['','읽었어요']};
const $=id=>document.getElementById(id);
const make=(tag,text,className)=>{const el=document.createElement(tag);if(text)el.textContent=text;if(className)el.className=className;return el;};
const button=(text,label,act)=>{const el=make('button',text,'btn');el.type='button';el.setAttribute('aria-label',label);el.onclick=act;return el;};
const clock=seconds=>`${Math.floor(seconds/60)}:${String(Math.floor(seconds%60)).padStart(2,'0')}`;
const isPDF=async file=>(await file.slice(0,1024).text()).includes('%PDF-');

export function createShelf(engine){
  let rows=[],reading=null,app,timer;

  const checkText=row=>row.checks.length?`확인할 마디 ${row.checks.length}개`:'확인할 마디 없음';
  function status(row){
    if(row.status==='waiting')return '앞의 악보를 읽은 뒤에 읽어요';
    if(row.status==='failed')return row.error;
    if(row.status==='ready')return `${row.measure_count}마디 · ${Number(row.bpm.toFixed(1))} BPM · ${checkText(row)}`;
    const {loading}=engine,spent=(performance.now()-row.began)/1000;
    if(loading&&!loading.done)return `악보 읽는 도구를 받고 있어요 (${megabytes(loading.sent)} / ${megabytes(loading.all)}MB)`;
    return `읽고 있어요 · ${row.page?`${row.page.page}/${row.page.pages}쪽 · `:''}${clock(spent)}${spent>SLOW?'\n인쇄 기능으로 만든 PDF는 몇 분 걸려요. 그동안 녹음해도 돼요.':''}`;
  }
  function paint(){
    $('shelf').replaceChildren(...rows.map(row=>{
      const li=make('li','',row.status),text=make('p',status(row),'shelf-status'),acts=make('div','','pair');
      li.append(make('strong',row.title),text);row.text=text;
      if(row.status==='failed')text.setAttribute('role','alert');
      if(row.status==='ready')acts.append(button('악보 보기',`${row.title} 보기`,()=>show(row)));
      if(row.again)acts.append(button('다시 읽기',`${row.title} 다시 읽기`,()=>{Object.assign(row,{status:'waiting',again:false});void next();}));
      acts.append(row.status==='reading'?button('취소',`${row.title} 읽기 취소`,()=>engine.cancel()):button('빼기',`${row.title} 빼기`,()=>remove(row)));
      li.append(acts);return li;
    }));
  }
  function remove(row){
    rows=rows.filter(other=>other!==row);paint();
    if(row.status==='ready')void app.scoresChanged();
  }

  async function next(){
    paint();
    if(reading)return;
    const row=rows.find(other=>other.status==='waiting');if(!row)return;
    reading=row;Object.assign(row,{status:'reading',began:performance.now(),page:null});paint();
    timer=setInterval(()=>{const now=status(row);if(row.text.textContent!==now)row.text.textContent=now;},500);
    try{
      if(row.file.size>MAX_BYTES)throw new Error('PDF가 너무 커요. 20MB까지 넣을 수 있어요.');
      if(!await isPDF(row.file))throw new Error('PDF 파일이 아니에요. 드럼 악보 PDF를 골라 주세요.');
      await engine.load();row.began=performance.now();
      const answer=await engine.run('read',{data:new Uint8Array(await row.file.arrayBuffer())},{note(page){row.page=page;}});
      if(answer.error)throw new Error(answer.error);
      Object.assign(row,answer,{status:'ready',id:crypto.randomUUID().replaceAll('-',''),file:null});
    }catch(error){
      if(error.kind==='cancelled')rows=rows.filter(other=>other!==row);
      else Object.assign(row,{status:'failed',error:error.message,again:Boolean(error.kind)});
    }
    clearInterval(timer);reading=null;
    // Chosen at once, unless another score already is.
    if(row.status==='ready')await app.scoresChanged($('beatScore').value||row.id);
    void next();
  }
  function add(files){
    for(const file of files)rows.push({title:file.name.replace(/\.pdf$/i,'').slice(0,160)||'PDF 악보',file,status:'waiting'});
    void next();
  }

  // ---- looking at what was read

  let shown=null,picked=null,view;
  // Made when the page is: the modules import each other in a ring.
  const makeView=()=>createScoreView($('scorePreview'),{states:STATES,onPick:pick,onFail(){$('scorePreview').hidden=true;$('previewText').textContent='악보를 그리지 못했어요. 분석에는 쓸 수 있어요.';}});
  const reasons=bar=>shown.checks.find(check=>check.bar===bar)?.reasons??[];
  function pick(bar,options){
    picked=bar;view.pick(bar,options);
    const why=bar===null?[]:reasons(bar);
    $('previewText').textContent=bar===null?(shown.checks.length?'‘?’가 있는 마디는 잘못 읽었을 수 있어요. PDF와 견주어 보고 쓰세요.':'잘못 읽은 것 같은 마디는 없어요.'):
      `${bar}마디 · ${why.length?why.join(' · '):'확인할 것이 없어요'}`;
  }
  async function show(row){
    shown=row;view.clear();
    $('previewTitle').textContent=row.title;
    $('previewSummary').textContent=status(row);
    $('previewNext').hidden=!row.checks.length;$('scorePreview').hidden=false;
    $('scoreSheet').showModal();pick(null);
    try{
      await engraver();
      if(shown!==row||!$('scoreSheet').open)return;
      const checks=new Set(row.checks.map(check=>check.bar));
      view.show(parseScore(row.xml),Array.from({length:row.measure_count},(_,i)=>({bar:i+1,state:checks.has(i+1)?'check':'read'})));
    }catch{$('scorePreview').hidden=true;$('previewText').textContent='악보 그리는 도구를 받지 못했어요. 분석에는 쓸 수 있어요.';}
  }

  return {
    list:()=>rows.filter(row=>row.status==='ready').map(({id,title,bpm})=>({id,title,bpm,kind:'PDF 악보'})),
    get:id=>rows.find(row=>row.status==='ready'&&row.id===id),
    attach(page){
      app=page;view=makeView();
      $('scoreFile').onchange=()=>{const files=[...$('scoreFile').files];$('scoreFile').value='';add(files);};
      $('previewNext').onclick=()=>{const bars=shown.checks.map(check=>check.bar);pick(bars.find(bar=>bar>(picked??0))??bars[0],{scroll:true});};
      $('scoreSheet').addEventListener('close',()=>{shown=null;view.clear();});
    }
  };
}
