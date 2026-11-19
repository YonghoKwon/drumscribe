'use strict';
const $ = id => document.getElementById(id);
const KIT = [['kick','킥'],['snare','스네어'],['side_stick','림'],['closed_hat','하이햇'],['open_hat','오픈 하이햇'],['pedal_hat','페달 하이햇'],['high_tom','스몰 탐'],['mid_tom','미들 탐'],['floor_tom','플로어 탐'],['crash','크래시'],['ride','라이드'],['ride_bell','라이드 벨'],['china','차이나'],['splash','스플래시']];
let pdfGhostCells = new Set();
let pdfId = null, pdfState, pdfScore, pdfXml, pdfBar = 0, pdfRenderer, pdfDraft = [], pdfDirty = false, drawVersion = 0, actionPending = false;
async function request(url, data) {
  const r = await fetch(url, data === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result = await r.json(); if (!r.ok) throw new Error(typeof result.detail === 'string' ? result.detail : '입력값을 확인해 주세요'); return result;
}
function message(text, error = false) { $(error ? 'pdfError':'pdfStatus').textContent = text; if (error) $('pdfStatus').textContent=''; $('pdfError').hidden = !error; }
async function action(fn) { if(actionPending)return;actionPending=true;setBusy(true);try { $('pdfError').hidden=true; await fn(); } catch(e) { message(e.message,true); } finally { actionPending=false;setBusy(false); } }
function cleanHit(h) { const result = {instrument:h.instrument,tick:h.tick}; for (const k of ['flam','ghost','accent','duration_quarters','tremolo_slashes']) if (h[k]!=null) result[k]=h[k]; return result; }
function navigationAllowed() { if (pdfDirty) { message('수정한 칸을 먼저 저장해 주세요',true); return false; } return true; }
function setBusy(value) { for (const el of document.querySelectorAll('#pdfEditor button, #pdfEditor select, #pdfEditor input, #pdfUpload, #pdfFile')) el.disabled=value; }
async function library() {
  const rows=await request('/api/scores'); $('pdfList').replaceChildren();
  if (!rows.length) $('pdfList').textContent='아직 저장한 악보가 없어요. 위에서 PDF 파일을 골라 주세요.';
  for (const row of rows) {
    const article=document.createElement('article'),title=document.createElement('span');
    title.className='score-name';
    title.textContent='PDF 악보 · '+row.title;
    const status=document.createElement('small');
    status.textContent=row.confirmed?'확정':row.status==='ready'?'확인 중':row.status==='failed'?'읽기 실패':'읽는 중';
    article.append(title,status);
    const open=document.createElement('button');open.className='btn';open.textContent='열기';open.disabled=row.status!=='ready';open.onclick=()=>action(()=>navigationAllowed()&&load(row.id));article.append(open);
    const remove=document.createElement('button');remove.className='btn quiet';remove.textContent='삭제';remove.disabled=['uploading','running','queued'].includes(row.status);
    remove.onclick=()=>action(async()=>{if (!confirm(`‘${row.title}’ 악보와 수정 이력을 삭제할까요?`)) return;
      await request(`/api/scores/${row.id}/delete`,{});if(row.id===pdfId){$('pdfEditor').hidden=true;pdfId=null;pdfDirty=false;history.replaceState({},'', '/scores.html');}await library();});article.append(remove);
    if(row.error){const error=document.createElement('p');error.className='hint';error.textContent=row.error;article.append(error);}
    $('pdfList').append(article);
  }
}
async function load(id, preferred) {
  const payload=await request(`/api/scores/${id}/score`);pdfId=id;pdfState=payload.state;pdfScore=payload.score;
  const response=await fetch(`/api/scores/${id}/assets/score.musicxml?v=${pdfState.revision}`,{cache:'no-store'});if(!response.ok)throw new Error('악보를 불러오지 못했어요');
  pdfXml=new DOMParser().parseFromString(await response.text(),'application/xml');
  $('pdfScanNotice').hidden=!pdfScore.bars.some(bar=>bar.scan_geometry);
  $('pdfTitle').textContent=pdfState.title;$('pdfBpm').value=pdfScore.bpm;mappingQuestions();
  if (![...$('pdfSignature').options].some(o=>o.value===pdfScore.time_signature)) $('pdfSignature').add(new Option(pdfScore.time_signature,pdfScore.time_signature));
  $('pdfSignature').value=pdfScore.time_signature;
  $('pdfMeasure').replaceChildren(...pdfScore.bars.map((bar,i)=>new Option(`${i+1}마디${localReviews(bar).length?' · 확인 필요':''}`,String(i))));
  $('pdfHistory').replaceChildren(...pdfState.history.map(h=>new Option(`${h.revision} · ${h.action}`,String(h.revision))));
  $('pdfHistory').value=String(Math.max(1,pdfState.revision-1));
  $('pdfMidi').hidden=!pdfState.confirmed;$('pdfMidi').href=`/api/jobs/${pdfState.practice_job_id}/midi`;
  $('pdfPractice').hidden=!pdfState.confirmed;$('pdfPractice').href=`/live.html?job=${pdfState.practice_job_id}`;
  $('pdfEditor').hidden=false;pdfDirty=false;
  pdfBar=Math.max(0,Math.min(pdfScore.bars.length-1,preferred??pdfScore.bars.findIndex(b=>localReviews(b).length)));
  await selectBar(pdfBar);await library();
}
function localReviews(bar) {
  return bar.review.filter(r => !(bar.scan_geometry && r.reason === '스캔한 악보는 틀릴 수 있으니 확인해 주세요') &&
    (!r.question || !pdfScore.questions?.some(q => q.id === r.question)));
}

function mappingQuestions() {
  const container=$('pdfQuestions');container.replaceChildren();
  const questions=pdfScore.questions||[];
  if(questions.length) {
    const kit=document.createElement('div');kit.className='pdf-kit';container.append(kit);
    const choices={...Object.fromEntries(KIT),cue_size:'작은 머리',normal_size:'보통 크기',from_text:'지시 위치부터 열기',whole_chord:'같은 기둥 전체',upper_head:'위쪽 머리만',reentry:'다시 들어올 때 닫기',as_read:'기보 지시에 따른 현재 배정',silence:'쉰 뒤 닫기',fill:'필인 마디에서 닫기',section:'다음 단락에서 종료',persistent:'다음 지시까지 유지',high_tom:'하이 탐',mid_tom:'미들 탐',floor_tom:'플로어 탐'};
    for(const q of questions) {
      const label=document.createElement('label');kit.append(label);label.textContent=q.prompt;
      if(!q.answer && q.review_measures?.length){
        const detail=document.createElement('details'), title=document.createElement('summary');
        title.textContent=`확인 필요 · 인쇄 마디 ${q.review_measures.length}개`;
        detail.append(title,document.createTextNode(q.review_reason+' '+q.review_measures.join(', ')));
        kit.append(detail);
      }
      const measures = q.affected_measures || [...new Set(pdfScore.bars
        .filter(b => b.review.some(r => r.question === q.id)).map(b => b.source_measure))];
      if(measures.length){
        const scope=document.createElement('details');
        const summary=document.createElement('summary');
        summary.textContent=`적용할 인쇄 마디 ${measures.length}개`;
        scope.append(summary,document.createTextNode(measures.join(', ')));
        kit.append(scope);
      }
      if(q.example){
        const canvas=document.createElement('canvas');canvas.width=160;canvas.height=100;label.append(canvas);
        const {page,xy,staff}=q.example, img=new Image(), pageWidth=pdfScore.pages[page-1].width;
        img.onload=()=>{const scale=img.naturalWidth/pageWidth,space=(staff[3]-staff[1])/4;
          canvas.getContext('2d').drawImage(img,(xy[0]-space*1.4)*scale,(staff[1]-space)*scale,space*4.4*scale,space*6*scale,42,0,76,100);};
        img.src=`/api/scores/${pdfId}/assets/page-${page}.png`;
      }
      if(q.answer){label.append(choices[q.answer]);continue;}
      const select=document.createElement('select');select.dataset.question=q.id;
      for(const name of q.choices)select.add(new Option(choices[name],name,false,name===q.default));
      label.append(select);
    }
    if(questions.some(q=>!q.answer)){
      const save=document.createElement('button');save.textContent='이 악보의 해석 확정';save.className='btn';save.id='pdfKitSave';
      save.onclick=()=>action(async()=>{if(!navigationAllowed())return;
        const answers=Object.fromEntries([...kit.querySelectorAll('select')].map(s=>[s.dataset.question,s.value]));
        await request(`/api/scores/${pdfId}/kit`,{revision:pdfState.revision,answers});await load(pdfId,pdfBar);});
      container.append(save);
    }
  }

}
const instrumentAbbreviations = {
  closed_hat:'HH', open_hat:'OH', pedal_hat:'PH', snare:'S', kick:'K', side_stick:'SS',
  high_tom:'T1', mid_tom:'T2', floor_tom:'FT', crash:'CR', ride:'RD', ride_bell:'RB',
  china:'CH', splash:'SP'
};
function labelNoteheads() {
  const container=$('pdfNotation');
  container.querySelectorAll('.instrument-abbreviation').forEach(node=>node.remove());
  if(!$('pdfLabels').checked || !pdfRenderer?.GraphicSheet)return;
  for(const measure of pdfRenderer.GraphicSheet.MeasureList.flat()){
    for(const entry of measure.staffEntries){
      for(const voice of entry.graphicalVoiceEntries){
        for(const note of voice.notes){
          const instrument=note.sourceNote.PlaybackInstrumentId?.replace(/^I_/,'');
          const head=note.getNoteheadSVGs()[note.vfnoteIndex];
          if(!head || !instrument)continue;
          const box=head.getBBox(), label=document.createElementNS(head.namespaceURI,'text');
          label.setAttribute('class','instrument-abbreviation');
          label.setAttribute('x',box.x+box.width/2);
          label.setAttribute('y',box.y-1);
          label.textContent=instrumentAbbreviations[instrument] || instrument;
          head.parentNode.append(label);
        }
      }
    }
  }
}
function renderReading(){
  pdfRenderer.render();
  drawGhostParentheses(pdfRenderer, $('pdfNotation'), pdfGhostCells);
  labelNoteheads();
}
$('pdfLabels').onchange=labelNoteheads;
async function selectBar(index) {
  history.replaceState({},'',`/scores.html?score=${pdfId}&bar=${index+1}`);
  pdfBar=index;const bar=pdfScore.bars[index];pdfDraft=bar.hits.map(cleanHit);pdfDirty=false;$('pdfMeasure').value=String(index);$('pdfReviewed').checked=false;
  const reviews=localReviews(bar);
  $('pdfReview').textContent=reviews.length?`확인 필요: ${[...new Set(reviews.map(r=>r.reason))].join(' / ')}`:bar.review.some(r=>r.question)?'위의 악보 해석에서 이 마디의 킷을 확인할 수 있습니다.':'자동으로 읽은 마디입니다. 원본과 대조해 주세요.';
  $('pdfSpecial').textContent=pdfDraft.some(h=>!Number.isInteger(h.tick)||h.flam)?'셋잇단·32분·꾸밈음 표시는 악보에 보존됩니다. 격자 바깥 위치는 이 편집기에서 바꾸지 않습니다.':'';
  grid(); const version=++drawVersion;
  const xml=pdfXml.cloneNode(true), measures=[...xml.querySelectorAll('part > measure')], selected=measures[index];
  const inherited=measures.slice(0,index+1).reverse().find(m=>m.querySelector('attributes'))?.querySelector('attributes')?.cloneNode(true);
  for (const m of measures) if(m!==selected)m.remove();
  if(!selected.querySelector('attributes')&&inherited)selected.prepend(inherited);selected.setAttribute('number',String(index+1));
  if(!pdfRenderer) pdfRenderer=new opensheetmusicdisplay.OpenSheetMusicDisplay($('pdfNotation'),{autoResize:false,backend:'svg',stretchLastSystemLine:true,drawTitle:false,drawPartNames:false,drawComposer:false});
  await pdfRenderer.load(xml);if(version!==drawVersion)return;pdfGhostCells=readGhostCells(xml);renderReading();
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
    for(;;){const state=await request(started.status_url);if(state.status==='failed')throw new Error(`${state.error} · 다른 PDF 파일을 골라 다시 시도해 주세요.`);
      const status=state.status==='queued' ? '앞선 작업이 끝나면 PDF를 읽습니다.' : 'PDF를 읽고 있습니다';
      if ($('pdfStatus').textContent!==status) message(status);
      if(state.status==='ready'){await load(state.id);break;}await new Promise(r=>setTimeout(r,350));}
    message('확인 필요 마디부터 대조해 주세요');
  }finally{$('pdfUpload').disabled=false;await library();}
});};
$('pdfMeasure').onchange=()=>action(async()=>{if(navigationAllowed())await selectBar(Number($('pdfMeasure').value));else $('pdfMeasure').value=String(pdfBar);});
for(const [id,delta] of [['pdfPrevious',-1],['pdfNext',1]])$(id).onclick=()=>action(()=>navigationAllowed()&&selectBar(Math.max(0,Math.min(pdfScore.bars.length-1,pdfBar+delta))));
$('pdfReviewNext').onclick=()=>action(()=>{if(!navigationAllowed())return;for(let j=1;j<=pdfScore.bars.length;j++){const i=(pdfBar+j)%pdfScore.bars.length;if(localReviews(pdfScore.bars[i]).length)return selectBar(i);}message('확인 필요 표시가 남은 마디가 없습니다');});
$('pdfBpm').oninput=()=>{pdfDirty=true;};$('pdfSignature').onchange=()=>{pdfDirty=true;grid();};
$('pdfSave').onclick=()=>action(async()=>{setBusy(true);try{const patch={revision:pdfState.revision,measure:pdfBar+1,hits:pdfDraft,bpm:Number($('pdfBpm').value),reviewed:$('pdfReviewed').checked};if($('pdfSignature').value!==pdfScore.time_signature)patch.time_signature=$('pdfSignature').value;await request(`/api/scores/${pdfId}/edit`,patch);await load(pdfId,pdfBar);message('수정 이력을 저장했습니다');}finally{setBusy(false);}});
for(const [id,operation] of [['pdfAdd','add'],['pdfRemove','delete']])$(id).onclick=()=>action(async()=>{if(!navigationAllowed())return;await request(`/api/scores/${pdfId}/edit`,{revision:pdfState.revision,measure:pdfBar+1,operation});await load(pdfId,pdfBar);});
$('pdfUndo').onclick=()=>action(async()=>{await request(`/api/scores/${pdfId}/restore`,{revision:Number($('pdfHistory').value)});await load(pdfId,pdfBar);message('이전 이력으로 되돌렸습니다');});
$('pdfConfirm').onclick=()=>action(async()=>{if(!navigationAllowed())return;pdfState=await request(`/api/scores/${pdfId}/confirm`,{revision:pdfState.revision});await load(pdfId,pdfBar);message('PDF 악보를 확정했습니다. 연주 점검 열기로 연습해 보세요');});
window.addEventListener('resize',()=>{if(pdfRenderer)renderReading();});
window.addEventListener('beforeunload',e=>{if(pdfDirty){e.preventDefault();e.returnValue='';}});
action(async()=>{await library();const id=new URLSearchParams(location.search).get('score');if(id){const bar=Number(new URLSearchParams(location.search).get('bar'));await load(id,Number.isSafeInteger(bar)&&bar>0 ? bar-1 : undefined);}});

// Show which PDF was picked (the native control is hidden behind a label button).
$('pdfFile').addEventListener('change', () => {
  const file = $('pdfFile').files[0];
  $('pdfFileName').textContent = file ? file.name : 'PDF 악보를 여기에 끌어다 놓아도 됩니다.';
  $('pdfDrop').classList.toggle('has-file',Boolean(file));
});

$('pdfDrop').addEventListener('drop', event => {
  if ($('pdfFile').disabled || !event.dataTransfer.files.length) return;
  $('pdfFile').files = event.dataTransfer.files;
  $('pdfFile').dispatchEvent(new Event('change'));
});
