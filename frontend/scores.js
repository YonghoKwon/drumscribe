'use strict';
const $ = id => document.getElementById(id);
const KIT = [['kick','킥'],['snare','스네어'],['side_stick','림'],['closed_hat','하이햇'],['open_hat','오픈 하이햇'],['pedal_hat','페달 하이햇'],['high_tom','스몰 탐'],['mid_tom','미들 탐'],['floor_tom','플로어 탐'],['crash','크래시'],['ride','라이드'],['ride_bell','라이드 벨'],['china','차이나'],['splash','스플래시']];
let pdfId = null, pdfState, pdfScore, pdfXml, pdfBar = 0, pdfRenderer, pdfDraft = [], pdfDirty = false, drawVersion = 0, actionPending = false;
async function request(url, data) {
  const r = await fetch(url, data === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result = await r.json(); if (!r.ok) throw new Error(typeof result.detail === 'string' ? result.detail : '입력값을 확인해 주세요'); return result;
}
function message(text, error = false) { $(error ? 'pdfError':'pdfStatus').textContent = text; $('pdfError').hidden = !error; }
async function action(fn) { if(actionPending)return;actionPending=true;setBusy(true);try { $('pdfError').hidden=true; await fn(); } catch(e) { message(e.message,true); } finally { actionPending=false;setBusy(false); } }
function cleanHit(h) { const result = {instrument:h.instrument,tick:h.tick}; for (const k of ['flam','ghost','accent','duration_quarters','tremolo_slashes']) if (h[k]!=null) result[k]=h[k]; return result; }
function navigationAllowed() { if (pdfDirty) { message('수정한 칸을 먼저 저장해 주세요',true); return false; } return true; }
function setBusy(value) { for (const el of document.querySelectorAll('#pdfEditor button, #pdfEditor select, #pdfEditor input, #pdfUpload, #pdfFile')) el.disabled=value; }
async function library() {
  const rows=await request('/api/scores'); $('pdfList').replaceChildren();
  for (const row of rows) {
    const article=document.createElement('article'),title=document.createElement('span');
    title.textContent=`${row.title} · ${row.confirmed?'확정한 PDF 악보':row.status==='ready'?'확인 중':row.status==='failed'?'읽기 실패':'읽는 중'}`; article.append(title);
    const open=document.createElement('button');open.className='btn';open.textContent='열기';open.disabled=row.status!=='ready';open.onclick=()=>action(()=>navigationAllowed()&&load(row.id));article.append(open);
    const remove=document.createElement('button');remove.className='btn quiet';remove.textContent='삭제';remove.disabled=['uploading','running','queued'].includes(row.status);
    remove.onclick=()=>action(async()=>{await request(`/api/scores/${row.id}/delete`,{});if(row.id===pdfId){$('pdfEditor').hidden=true;pdfId=null;pdfDirty=false;}await library();});article.append(remove);
    if(row.error){const error=document.createElement('p');error.className='hint';error.textContent=row.error;article.append(error);}
    $('pdfList').append(article);
  }
}
async function load(id, preferred) {
  const payload=await request(`/api/scores/${id}/score`);pdfId=id;pdfState=payload.state;pdfScore=payload.score;
  const response=await fetch(`/api/scores/${id}/assets/score.musicxml?v=${pdfState.revision}`,{cache:'no-store'});if(!response.ok)throw new Error('악보를 불러오지 못했어요');
  pdfXml=new DOMParser().parseFromString(await response.text(),'application/xml');
  $('pdfTitle').textContent=pdfState.title;$('pdfBpm').value=pdfScore.bpm;mappingQuestions();
  if (![...$('pdfSignature').options].some(o=>o.value===pdfScore.time_signature)) $('pdfSignature').add(new Option(pdfScore.time_signature,pdfScore.time_signature));
  $('pdfSignature').value=pdfScore.time_signature;
  $('pdfMeasure').replaceChildren(...pdfScore.bars.map((bar,i)=>new Option(`${i+1}마디${bar.review.length?' · 확인 필요':''}`,String(i))));
  $('pdfHistory').replaceChildren(...pdfState.history.map(h=>new Option(`${h.revision} · ${h.action}`,String(h.revision))));
  $('pdfHistory').value=String(Math.max(1,pdfState.revision-1));
  $('pdfPractice').hidden=!pdfState.confirmed;$('pdfPractice').href=`/live.html?job=${pdfState.practice_job_id}`;
  $('pdfEditor').hidden=false;pdfDirty=false;
  pdfBar=Math.max(0,Math.min(pdfScore.bars.length-1,preferred??pdfScore.bars.findIndex(b=>b.review.length)));
  await selectBar(pdfBar);await library();history.replaceState({},'',`/scores.html?score=${id}`);
}
function mappingQuestions() {
  const container=$('pdfQuestions');container.replaceChildren();
  const questions=pdfScore.questions||[], toms=questions.filter(q=>q.example);
  if(toms.length) {
    const kit=document.createElement('div');kit.className='pdf-kit';container.append(kit);
    const choices={high_tom:'하이 탐',mid_tom:'미들 탐',floor_tom:'플로어 탐'};
    for(const q of toms) {
      const label=document.createElement('label');kit.append(label);label.textContent=q.prompt;
      const canvas=document.createElement('canvas');canvas.width=160;canvas.height=100;label.append(canvas);
      const {page,xy,staff}=q.example, img=new Image(), pageWidth=pdfScore.pages[page-1].width;
      img.onload=()=>{const scale=img.naturalWidth/pageWidth,space=(staff[3]-staff[1])/4;
        canvas.getContext('2d').drawImage(img,(xy[0]-space*1.4)*scale,(staff[1]-space)*scale,space*4.4*scale,space*6*scale,42,0,76,100);};
      img.src=`/api/scores/${pdfId}/assets/page-${page}.png`;
      if(q.answer){label.append(choices[q.answer]);continue;}
      const select=document.createElement('select');select.dataset.question=q.id;
      for(const name of q.choices)select.add(new Option(choices[name],name,false,name===q.default));
      label.append(select);
    }
    if(toms.some(q=>!q.answer)){
      const save=document.createElement('button');save.textContent='이 악보의 탐 배치 확정';save.className='btn';save.id='pdfKitSave';
      save.onclick=()=>action(async()=>{if(!navigationAllowed())return;
        const answers=Object.fromEntries([...kit.querySelectorAll('select')].map(s=>[s.dataset.question,s.value]));
        await request(`/api/scores/${pdfId}/kit`,{revision:pdfState.revision,answers});await load(pdfId,pdfBar);});
      container.append(save);
    }
  }
  for(const question of questions.filter(q=>!q.example)) {
    const line=document.createElement('p');line.className='hint';
    if(question.answer){line.textContent=`확인 완료: X 음표는 ${question.answer==='ride'?'라이드':'하이햇'} · 악보 전체에 적용했습니다`;container.append(line);continue;}
    line.textContent=`확인 필요: ${question.prompt}`;container.append(line);
    if(question.reason){const reason=document.createElement('p');reason.className='hint';reason.textContent=question.reason;container.append(reason);}
    const actions=document.createElement('div');actions.className='pdf-actions';
    for(const [instrument,label] of [['closed_hat','하이햇'],['ride','라이드']]) {
      const button=document.createElement('button');button.type='button';button.className='btn';button.textContent=`${label} · 전체 적용`;
      button.dataset.mapping=instrument;
      button.onclick=()=>action(async()=>{if(!navigationAllowed())return;await request(`/api/scores/${pdfId}/mapping`,{revision:pdfState.revision,question_id:question.id,instrument});await load(pdfId,pdfBar);message('악보 전체에 적용하고 이력을 저장했습니다');});
      actions.append(button);
    }
    container.append(actions);
  }
}
function drawEngraving(bar, atlas) {
  const container=$('pdfNotation');
  const add=(parent,name,attrs)=>{
    const node=document.createElementNS('http://www.w3.org/2000/svg',name);
    for(const [key,value] of Object.entries(attrs))node.setAttribute(key,value);
    parent.append(node);return node;
  };
  const [x0,y0,x1,y1]=bar.source_rect;
  container.replaceChildren();
  const svg=add(container,'svg',{viewBox:[x0,y0,x1-x0,y1-y0].join(' '),width:'100%',role:'img','aria-label':'가져온 마디 표기'});
  const byPosition=new Map(bar.symbols.map(g=>[[g.x,g.y].join(','),g]));
  const heads=new Set([0xe0a2,0xe0a3,0xe0a4,0xe0a9,0xe0b3,0xe0be,0xe0bf,0xe0db]);
  const glyph=(code,x,y,size)=>{
    if(!atlas[code])return;
    const [units,d]=atlas[code],scale=size/units;
    add(svg,'path',{d,transform:`translate(${x} ${y}) scale(${scale} ${-scale})`});
  };
  for(const p of bar.paths)add(svg,'path',{d:p.d,fill:p.fill?'currentColor':'none',stroke:p.stroke===null?'none':'currentColor','stroke-width':p.stroke??0});
  for(const g of bar.symbols)if(!heads.has(g.code))glyph(g.code,g.x,g.y,g.size);
  const space=(bar.staff_rect[3]-bar.staff_rect[1])/4;
  for(const h of [...bar.hits,...bar.tie_continuations||[]]){
    for(const item of [h,...h.graces||[]]){
      const g=byPosition.get(item.source_xy.join(','));
      if(g)glyph(Number(item.source_head),item.source_xy[0],bar.staff_rect[1]+item.source_step*space/2,g.size);
    }
  }
  for(const t of bar.engraving_text){
    const key=t.font+'/'+t.text.codePointAt(0);
    if(atlas[key]){glyph(key,t.x,t.y,t.size);continue;}
    const node=add(svg,'text',{x:t.x,y:t.y,'font-size':t.size,'font-family':'serif'});node.textContent=t.text;
  }
}
async function selectBar(index) {
  pdfBar=index;const bar=pdfScore.bars[index];pdfDraft=bar.hits.map(cleanHit);pdfDirty=false;$('pdfMeasure').value=String(index);$('pdfReviewed').checked=false;
  $('pdfReview').textContent=bar.review.length?`확인 필요: ${[...new Set(bar.review.map(r=>r.reason))].join(' / ')}`:'자동으로 읽은 마디입니다. 원본과 대조해 주세요.';
  $('pdfSpecial').textContent=pdfDraft.some(h=>!Number.isInteger(h.tick)||h.flam)?'셋잇단·32분·꾸밈음 표시는 악보에 보존됩니다. 격자 바깥 위치는 이 편집기에서 바꾸지 않습니다.':'';
  grid(); const version=++drawVersion;
  const atlas=pdfScore.pages[bar.page-1]?.glyph_atlas;
  if(bar.engraved&&atlas&&bar.symbols.every(g=>atlas[g.code])){
    pdfRenderer=null;drawEngraving(bar,atlas);
  }else{
  const xml=pdfXml.cloneNode(true), measures=[...xml.querySelectorAll('part > measure')], selected=measures[index];
  const inherited=measures.slice(0,index+1).reverse().find(m=>m.querySelector('attributes'))?.querySelector('attributes')?.cloneNode(true);
  for (const m of measures) if(m!==selected)m.remove();
  if(!selected.querySelector('attributes')&&inherited)selected.prepend(inherited);selected.setAttribute('number',String(index+1));
  if(!pdfRenderer) pdfRenderer=new opensheetmusicdisplay.OpenSheetMusicDisplay($('pdfNotation'),{autoResize:false,backend:'svg',drawTitle:false,drawPartNames:false,drawComposer:false});
  await pdfRenderer.load(xml);if(version!==drawVersion)return;pdfRenderer.render();
  }
  if(bar.source_rect&&bar.page) {
    const img=new Image();img.src=`/api/scores/${pdfId}/assets/page-${bar.page}.png`;
    await img.decode();if(version!==drawVersion)return;
    const page=pdfScore.pages[bar.page-1],scale=img.naturalWidth/page.width,[x0,y0,x1,y1]=bar.source_rect,canvas=$('pdfCrop');
    canvas.width=Math.round((x1-x0)*scale);canvas.height=Math.round((y1-y0)*scale);
    canvas.getContext('2d').drawImage(img,x0*scale,y0*scale,canvas.width,canvas.height,0,0,canvas.width,canvas.height);canvas.hidden=false;$('pdfNoCrop').hidden=true;
  } else {$('pdfCrop').hidden=true;$('pdfNoCrop').hidden=false;}
}
function grid() {
  const signature=$('pdfSignature').value.split('/').map(Number),count=signature[0]*16/signature[1];
  const table=$('pdfGrid');table.replaceChildren();const thead=table.createTHead(),tr=thead.insertRow();tr.append(document.createElement('th'));
  for(let t=0;t<count;t++){const th=document.createElement('th');th.scope='col';th.textContent=t%4===0?String(t/4+1):['','e','&','a'][t%4];tr.append(th);}
  const body=table.createTBody();for(const [name,label] of KIT){const row=body.insertRow(),th=document.createElement('th');th.scope='row';th.textContent=label;row.append(th);
    for(let tick=0;tick<count;tick++){const cell=row.insertCell(),button=document.createElement('button');button.type='button';const on=pdfDraft.some(h=>h.instrument===name&&h.tick===tick);
      button.setAttribute('aria-pressed',String(on));button.setAttribute('aria-label',`${label} ${tick+1}번째 칸`);button.textContent=on?'●':'·';
      button.onclick=()=>{if(on)pdfDraft=pdfDraft.filter(h=>!(h.instrument===name&&h.tick===tick));else pdfDraft.push({instrument:name,tick});pdfDirty=true;grid();};cell.append(button);}}
}
$('pdfForm').onsubmit=event=>{event.preventDefault();action(async()=>{
  if(!navigationAllowed())return;const file=$('pdfFile').files[0];if(!file){message('PDF 파일을 먼저 골라 주세요',true);return};
  const form=new FormData();form.append('file',file);$('pdfUpload').disabled=true;message('PDF를 읽고 있습니다');
  try {const r=await fetch('/api/scores',{method:'POST',body:form}),started=await r.json();if(!r.ok)throw new Error(started.detail);
    for(;;){const state=await request(started.status_url);if(state.status==='failed')throw new Error(state.error);if(state.status==='ready'){await load(state.id);break;}await new Promise(r=>setTimeout(r,350));}
    message('확인 필요 마디부터 대조해 주세요');
  }finally{$('pdfUpload').disabled=false;await library();}
});};
$('pdfMeasure').onchange=()=>action(async()=>{if(navigationAllowed())await selectBar(Number($('pdfMeasure').value));else $('pdfMeasure').value=String(pdfBar);});
for(const [id,delta] of [['pdfPrevious',-1],['pdfNext',1]])$(id).onclick=()=>action(()=>navigationAllowed()&&selectBar(Math.max(0,Math.min(pdfScore.bars.length-1,pdfBar+delta))));
$('pdfReviewNext').onclick=()=>action(()=>{if(!navigationAllowed())return;for(let j=1;j<=pdfScore.bars.length;j++){const i=(pdfBar+j)%pdfScore.bars.length;if(pdfScore.bars[i].review.length)return selectBar(i);}message('확인 필요 표시가 남은 마디가 없습니다');});
$('pdfBpm').oninput=()=>{pdfDirty=true;};$('pdfSignature').onchange=()=>{pdfDirty=true;grid();};
$('pdfSave').onclick=()=>action(async()=>{setBusy(true);try{const patch={revision:pdfState.revision,measure:pdfBar+1,hits:pdfDraft,bpm:Number($('pdfBpm').value),reviewed:$('pdfReviewed').checked};if($('pdfSignature').value!==pdfScore.time_signature)patch.time_signature=$('pdfSignature').value;await request(`/api/scores/${pdfId}/edit`,patch);await load(pdfId,pdfBar);message('수정 이력을 저장했습니다');}finally{setBusy(false);}});
for(const [id,operation] of [['pdfAdd','add'],['pdfRemove','delete']])$(id).onclick=()=>action(async()=>{if(!navigationAllowed())return;await request(`/api/scores/${pdfId}/edit`,{revision:pdfState.revision,measure:pdfBar+1,operation});await load(pdfId,pdfBar);});
$('pdfUndo').onclick=()=>action(async()=>{await request(`/api/scores/${pdfId}/restore`,{revision:Number($('pdfHistory').value)});await load(pdfId,pdfBar);message('이전 이력으로 되돌렸습니다');});
$('pdfConfirm').onclick=()=>action(async()=>{if(!navigationAllowed())return;pdfState=await request(`/api/scores/${pdfId}/confirm`,{revision:pdfState.revision});await load(pdfId,pdfBar);message('PDF 악보를 확정했습니다. 연주 점검 열기로 연습해 보세요');});
window.addEventListener('resize',()=>{if(pdfRenderer)pdfRenderer.render();});
window.addEventListener('beforeunload',e=>{if(pdfDirty){e.preventDefault();e.returnValue='';}});
action(async()=>{await library();const id=new URLSearchParams(location.search).get('score');if(id)await load(id);});

// Show which PDF was picked (the native control is hidden behind a label button).
$('pdfFile').addEventListener('change', () => {
  const file = $('pdfFile').files[0];
  $('pdfFileName').textContent = file ? file.name : '아직 고른 파일이 없어요';
});
