// The PDF review screen, and which of the two views the address asks for.
import {$,RequestError,ask,closeSheets,el,removeScore,renameScore,request,showVersions,timeText} from './score-ui.mjs?v=round-ux4';
import {hideLibrary,showLibrary,startLibrary} from './score-library.mjs?v=round-ux4';
import {KIT,METERS,NAMES,ROWS,changeText,changes,cleanHit,columns,barTicks,explain,findBar,localReviews,markPoints,meterHint,nextReview,numbersText,onlyReason,
  overflowText,rangeText,reapply,reasons,remedy,reviewIndexes,sameHits,sameReason,signatureRange,toggleHit,usedInstruments} from './score-edit.mjs?v=round-ux4b';

let id=null,state=null,score=null,emptyXml=null,measures=[],index=0,draft=[],saved=[],total=0,allRows=false,labels=false;
let renderer=null,ghosts=new Set(),drawing=0,busy=false,leaving=false,kitLater=false,message='';

const bar=()=>score.bars[index];
const dirty=()=>Boolean(score)&&!sameHits(draft,saved);
const row=()=>({id,kind:'pdf',title:state.title,versions:(state.backing_jobs??[]).length});
const address=()=>`/scores.html?score=${id}&bar=${index+1}`;
const questions=()=>(score.questions??[]).filter(q=>!q.answer);

function fail(error){
  const text=error instanceof RequestError&&error.offline?
    (dirty()?'연결이 끊겨서 저장하지 못했어요. 고친 내용은 그대로 있으니 잠시 뒤에 다시 눌러 주세요.':'연결이 끊겨서 하지 못했어요. 잠시 뒤에 다시 눌러 주세요.'):error.message;
  $('rvError').textContent=text;$('rvError').hidden=false;$('rvError').scrollIntoView({block:'nearest'});
}
async function run(fn){
  if(busy)return;
  busy=true;$('rvError').hidden=true;$('reviewView').setAttribute('aria-busy','true');
  try{await fn();}catch(error){fail(error);}
  finally{busy=false;$('reviewView').removeAttribute('aria-busy');}
}

// Every way of leaving an edited bar goes through here.
async function guard(next){
  if(!dirty())return next();
  const answer=await ask({title:'저장하지 않은 수정이 있어요',lines:[`${index+1}마디에서 ${changes(saved,draft).map(c=>changeText(c,bar())).slice(0,4).join(', ')||'고친 내용'}`],
    choices:[['save','저장하고 계속'],['drop','버리고 계속'],[null,'취소']]});
  if(answer==='save'){if(await save())return next();}
  else if(answer==='drop'){draft=[...saved];drawBar();return next();}
}

/* Loading */
async function load(preferred,{keepTotal=false}={}){
  const target=id,payload=await request(`/api/scores/${target}/score`);
  const response=await fetch(`/api/scores/${target}/assets/score.musicxml?v=${payload.state.revision}`,{cache:'no-store'}).catch(()=>null);
  if(!response?.ok)throw new RequestError('연결이 끊겼어요',0);
  const xml=new DOMParser().parseFromString(await response.text(),'application/xml');
  if(target!==id)return;
  state=payload.state;score=payload.score;
  measures=[...xml.querySelectorAll('part > measure')];
  for(const m of measures)m.remove();
  emptyXml=xml;
  const left=reviewIndexes(score);
  total=keepTotal?Math.max(total,left.length):left.length;
  await show(Math.max(0,Math.min(score.bars.length-1,preferred??left[0]??0)));
}
async function openReview(target,at){
  hideLibrary();closeSheets();
  id=target;score=null;kitLater=false;allRows=false;message='';
  $('reviewView').hidden=false;document.body.classList.add('reviewing');
  $('rvTitle').textContent='악보를 여는 중';$('rvCount').textContent='';$('rvName').textContent='';
  $('reviewView').classList.add('loading');
  if(new URLSearchParams(location.search).get('score')!==target)history.pushState({review:true},'',`/scores.html?score=${target}`);
  try{await load(at);}
  catch(error){
    if(target!==id)return;
    history.replaceState({},'','/scores.html');
    await closeReview(error.offline?'연결이 끊겨서 악보를 열지 못했어요.':error.message);
  }
}
function closeReview(text){
  id=null;score=null;draft=saved=[];drawing++;closeSheets();
  $('reviewView').hidden=true;document.body.classList.remove('reviewing');
  return showLibrary(text);
}
function leave(){
  if(history.state?.review){leaving=true;history.back();}
  else{history.replaceState({},'','/scores.html');void closeReview();}
}
addEventListener('popstate',()=>{
  if(dirty()&&!leaving){
    // The address already changed; put it back until the question is answered.
    history.pushState({review:true},'',address());closeSheets();
    void guard(leave);
    return;
  }
  leaving=false;route();
});
function route(){
  const query=new URLSearchParams(location.search),target=query.get('score'),at=Number(query.get('bar'));
  const wanted=Number.isSafeInteger(at)&&at>0?at-1:undefined;
  if(!target){if(id||$('libraryView').hidden)void closeReview();return;}
  if(target!==id)void openReview(target,wanted);
  else if(score&&wanted!==undefined&&wanted!==index)void run(()=>show(Math.min(wanted,score.bars.length-1)));
}
addEventListener('beforeunload',event=>{if(dirty()){event.preventDefault();event.returnValue='';}});

/* One bar */
async function show(at){
  index=at;saved=bar().hits.map(cleanHit);draft=[...saved];
  history.replaceState(history.state,'',address());
  $('reviewView').classList.remove('loading');
  document.title=`${state.title} · drumscribe`;
  if(!kitLater&&questions().length){drawKit();return;}
  $('rvKit').hidden=true;$('rvBar').hidden=$('rvTools').hidden=$('rvReason').hidden=false;
  drawBar();
  $('rvBody').scrollTop=0;$('rvGridScroll').scrollLeft=0;
  await drawPictures();
}
function drawBar(){
  const left=reviewIndexes(score),position=left.indexOf(index),flagged=position>=0,edited=dirty(),b=bar();
  $('rvTitle').textContent=`${index+1}마디`;
  $('rvName').textContent=state.title;$('rvName').title=state.title;
  $('rvCount').textContent=flagged?`확인할 마디 ${total}개 중 ${total-left.length+position+1}번째`:left.length?`확인할 마디 ${left.length}개 남음`:'확인할 마디가 없어요';
  const list=reasons(score,b),fix=flagged?remedy(score,b):null;
  $('rvReason').dataset.tone=flagged?'check':'plain';
  $('rvReasonText').replaceChildren(...(message?[el('p',{className:'rv-done',textContent:message})]:[]),
    ...(flagged?list.slice(0,1).map(text=>el('p',{textContent:text})):message?[]:[el('p',{textContent:left.length?'이 마디는 문제없이 읽었어요. 다르면 아래 칸을 눌러 고쳐 주세요.':'모두 읽었어요. 원본과 다른 마디가 있으면 고치고, 없으면 확정해 주세요.'})]),
    );
  $('rvReasons').hidden=!flagged||list.length<2;$('rvReasons').textContent=`외 ${list.length-1}개`;
  $('rvReasons').setAttribute('aria-label',`확인할 이유 ${list.length}개 모두 보기`);
  $('rvReasons').onclick=()=>void ask({title:`${index+1}마디를 확인할 이유`,lines:[el('ul',{className:'sc-lines'},...list.map(text=>el('li',{textContent:text})))],choices:[[null,'닫기']]});
  $('rvRemedy').hidden=!fix;$('rvRemedy').textContent=fix==='tempo'?'빠르기 고치기':'박자 고치기';
  $('rvRemedy').onclick=fix==='tempo'?openTempo:openMeter;
  const same=flagged?sameReason(score,onlyReason(score,b)):[];
  $('rvPass').hidden=same.length<5;$('rvPass').replaceChildren(el('span',{textContent:`같은 이유 ${same.length}마디`}),' ',el('span',{textContent:'한꺼번에 넘기기'}));
  $('rvPass').onclick=()=>void run(()=>guard(passSame));
  $('rvReadLabel').textContent=edited?'읽은 악보 · 저장하면 바뀌어요':'읽은 악보';
  $('rvPrevious').disabled=index===0;$('rvNext').disabled=index===score.bars.length-1;
  $('rvGo').replaceChildren(el('strong',{textContent:String(index+1)}),` / ${score.bars.length}마디`);
  $('rvGo').setAttribute('aria-label',`마디 고르기. 지금 ${index+1}마디, 전체 ${score.bars.length}마디`);
  $('rvMeter').replaceChildren('박자 ',el('strong',{textContent:b.time_signature}));
  $('rvMeter').setAttribute('aria-label',`${index+1}마디 박자 ${b.time_signature} 바꾸기`);
  drawGrid();drawActions();
}
function drawActions(){
  const left=reviewIndexes(score),others=left.filter(i=>i!==index),edited=dirty();
  $('rvPrimary').textContent=edited?(others.length?'저장하고 다음 확인':'저장하기'):others.length?'맞아요, 다음 확인':left.length?'맞아요, 확인 끝내기':state.confirmed?'연습':'확정하고 연습';
  $('rvPrimary').onclick=()=>void run(edited||left.length?approve:finish);
  $('rvSecond').hidden=!left.length&&!edited;
  $('rvSecond').textContent='바로 연습';$('rvSecond').setAttribute('aria-label','지금 확정하고 바로 연습');
  $('rvSecond').onclick=()=>void run(()=>guard(finish));
}

const SPECIAL={ghost:['( )','고스트'],accent:['>','악센트'],flam:['꾸','꾸밈음']};
function drawGrid(){
  const b=bar(),cells=columns(b),table=$('rvGrid'),used=usedInstruments(score,draft);
  const names=allRows||!used.length?ROWS:used,key=JSON.stringify([id,index,cells.length,b.time_signature,names]);
  $('rvAllRows').hidden=used.length===ROWS.length||!used.length;
  $('rvAllRows').textContent=allRows?'쓰인 악기만 보기':'전체 악기 보기';$('rvAllRows').setAttribute('aria-expanded',String(allRows));
  if(table.dataset.key!==key){
    table.dataset.key=key;table.replaceChildren();
    const head=table.createTHead().insertRow();head.append(el('td'));
    for(const c of cells)head.append(el('th',{scope:'col',textContent:c.label,data:{start:c.start,shade:c.shade,strong:c.strong}}));
    const body=table.createTBody();
    for(const name of names){
      const line=body.insertRow();line.append(el('th',{scope:'row',textContent:NAMES[name]}));
      for(const c of cells){
        const button=el('button',{type:'button',data:{name,tick:c.tick}});
        button.onclick=()=>{draft=toggleHit(draft,saved,name,c.tick);message='';drawBar();};
        line.append(el('td',{data:{start:c.start,shade:c.shade}},button));
      }
    }
  }
  for(const button of table.querySelectorAll('button')){
    const {name}=button.dataset,tick=Number(button.dataset.tick),hit=draft.find(h=>h.instrument===name&&h.tick===tick);
    const marks=hit?Object.keys(SPECIAL).filter(k=>hit[k]):[],off=draft.filter(h=>h.instrument===name&&h.tick>tick&&h.tick<tick+1).length;
    button.setAttribute('aria-pressed',String(Boolean(hit)));
    button.textContent=marks.map(k=>SPECIAL[k][0]).join(' ');
    button.toggleAttribute('data-off',off>0);
    button.setAttribute('aria-label',[NAMES[name],cells[tick].name,...marks.map(k=>SPECIAL[k][1]),off&&`칸 사이에 음 ${off}개`].filter(Boolean).join(' '));
  }
  const limit=barTicks(b),between=draft.filter(h=>!Number.isInteger(h.tick)&&h.tick<limit).length,late=draft.filter(h=>h.tick>=limit).length;
  const flams=draft.filter(h=>h.flam||bar().hits.some(x=>x.graces?.length&&x.instrument===h.instrument&&x.tick===h.tick)).length;
  const notes=[late&&`박자표 ${b.time_signature}보다 뒤에 음이 ${late}개 더 있어요. 박자가 맞는지 먼저 봐 주세요.`,
    (between||flams)&&`${[between&&`칸 사이의 음(셋잇단·32분) ${between}개`,flams&&`꾸밈음 ${flams}개`].filter(Boolean).join('와 ')}는 그대로 지켜서 저장해요.${between?' 주황 점으로 보여요.':''}`,b.pickup_quarters&&`${barTicks(b)/4}박만 있는 못갖춘마디예요.`].filter(Boolean);
  $('rvSpecial').textContent=notes.join(' ');$('rvSpecial').hidden=!notes.length;
}

/* Pictures */
async function pageImage(number){
  const image=new Image();
  for(const name of [`page-${number}-large.png`,`page-${number}.png`]){
    image.src=`/api/scores/${id}/assets/${name}`;
    try{await image.decode();return image;}catch{/* Scores read before this version only have the smaller page. */}
  }
  return null;
}
let page=null;
async function crop(b){
  const key=id+':'+b.page;
  if(page?.key!==key)page={key,image:await pageImage(b.page)};
  const {image}=page;if(!image)return null;
  const scale=image.naturalWidth/score.pages[b.page-1].width,[x0,y0,x1,y1]=b.source_rect;
  const canvas=document.createElement('canvas'),width=Math.max(1,Math.round((x1-x0)*scale)),height=Math.max(1,Math.round((y1-y0)*scale));
  canvas.width=width;canvas.height=height;
  const pen=canvas.getContext('2d',{willReadFrequently:true});
  pen.fillStyle='white';pen.fillRect(0,0,width,height);
  pen.drawImage(image,x0*scale,y0*scale,width,height,0,0,width,height);
  // Empty paper above and below would only make the notes smaller.
  const pixels=pen.getImageData(0,0,width,height).data,ink=y=>{for(let x=0;x<width;x++)if(pixels[(y*width+x)*4+1]<170)return true;return false;};
  let top=0,bottom=height-1;while(top<height-1&&!ink(top))top++;while(bottom>top&&!ink(bottom))bottom--;
  const pad=Math.round(5*scale);top=Math.max(0,top-pad);bottom=Math.min(height,bottom+pad);
  if(bottom-top<10){top=0;bottom=height;}
  const result=document.createElement('canvas');result.width=width;result.height=bottom-top;
  const out=result.getContext('2d');out.drawImage(canvas,0,top,width,bottom-top,0,0,width,bottom-top);
  out.strokeStyle='#c2700f';out.lineWidth=1.4*scale;
  const half=b.staff_rect?(b.staff_rect[3]-b.staff_rect[1])/4*.6:3; // Marks sit on the left edge of a notehead.
  for(const [x,y] of markPoints(score,b)){out.beginPath();out.arc((x+half-x0)*scale,(y-y0)*scale-top,7*scale,0,Math.PI*2);out.stroke();}
  return result;
}
async function drawPictures(){
  const mine=++drawing,b=bar();
  const original=b.source_rect&&b.page?await crop(b).catch(()=>null):null;
  if(mine!==drawing)return;
  $('rvCrop').hidden=!original;$('rvNoCrop').hidden=Boolean(original);$('rvOriginal').disabled=!original;
  if(original){
    const canvas=$('rvCrop');canvas.width=original.width;canvas.height=original.height;canvas.getContext('2d').drawImage(original,0,0);
  }else $('rvNoCrop').textContent=b.page?'원본 그림을 불러오지 못했어요':'새로 넣은 마디라서 원본이 없어요';
  const xml=emptyXml.cloneNode(true),measure=xml.importNode(measures[index],true);
  if(!measure.querySelector('attributes')){
    const before=measures.slice(0,index).reverse().find(m=>m.querySelector('attributes'));
    if(before)measure.prepend(xml.importNode(before.querySelector('attributes'),true));
  }
  measure.setAttribute('number',String(index+1));
  // Text above the staff belongs to the original; here it would shrink the notes.
  for(const direction of measure.querySelectorAll('direction'))if(direction.querySelector('metronome'))direction.remove();
  xml.querySelector('part').append(measure);
  const holder=$('rvNotation');holder.classList.add('measuring');
  try{
    renderer??=new opensheetmusicdisplay.OpenSheetMusicDisplay(holder,{autoResize:false,backend:'svg',stretchLastSystemLine:true,drawTitle:false,drawPartNames:false,drawComposer:false,drawMeasureNumbers:false});
    renderer.EngravingRules.PercussionOneLineCutoff=0; // Always five lines, like the original beside it.
    await renderer.load(xml);
    if(mine!==drawing)return;
    ghosts=readGhostCells(xml);renderer.render();
    drawGhostParentheses(renderer,holder,ghosts);drawLabels();fitNotation();
  }finally{if(mine===drawing)holder.classList.remove('measuring');}
}
function fitNotation(){
  const svg=$('rvNotation').querySelector('svg');if(!svg)return;
  const box=svg.getBBox(),pad=6;
  svg.setAttribute('viewBox',`${box.x-pad} ${box.y-pad} ${box.width+pad*2} ${box.height+pad*2}`);
  svg.removeAttribute('width');svg.removeAttribute('height');svg.removeAttribute('style');
}
const SHORT={closed_hat:'HH',open_hat:'OH',pedal_hat:'PH',snare:'S',kick:'K',side_stick:'SS',high_tom:'T1',mid_tom:'T2',floor_tom:'FT',crash:'CR',ride:'RD',ride_bell:'RB',china:'CH',splash:'SP'};
function drawLabels(){
  if(!labels||!renderer?.GraphicSheet)return;
  for(const measure of renderer.GraphicSheet.MeasureList.flat())for(const entry of measure.staffEntries)for(const voice of entry.graphicalVoiceEntries)for(const note of voice.notes){
    const instrument=note.sourceNote.PlaybackInstrumentId?.replace(/^I_/,''),head=note.getNoteheadSVGs()[note.vfnoteIndex];
    if(!head||!instrument)continue;
    const box=head.getBBox(),label=document.createElementNS(head.namespaceURI,'text');
    label.setAttribute('class','instrument-abbreviation');label.setAttribute('x',box.x+box.width/2);label.setAttribute('y',box.y-1);
    label.textContent=SHORT[instrument]??instrument;head.parentNode.append(label);
  }
}
function zoom(title,node){
  $('zoomTitle').textContent=title;$('zoomBody').replaceChildren(node);$('zoomSheet').showModal();$('zoomBody').scrollTo(0,0);
}
$('rvOriginal').onclick=()=>{
  const source=$('rvCrop'),copy=el('canvas',{width:source.width,height:source.height});
  copy.getContext('2d').drawImage(source,0,0);zoom(`${index+1}마디 PDF 원본`,copy);
};
$('rvRead').onclick=()=>{const svg=$('rvNotation').querySelector('svg');if(svg)zoom(`${index+1}마디 읽은 악보`,svg.cloneNode(true));};

/* Saving */
async function send(patch){
  try{
    state=await request(`/api/scores/${id}/edit`,{revision:state.revision,drop_overflow:false,...patch});
    return true;
  }catch(error){
    if(error.code==='overflow')return dropOrKeep(error.detail.overflow,patch);
    if(error.code==='revision')return changedElsewhere(patch);
    throw error;
  }
}
async function dropOrKeep(rows,patch){
  const count=rows.reduce((sum,r)=>sum+r.count,0),lines=overflowText(rows),meter=Boolean(patch.time_signature);
  const answer=await ask({title:`음 ${count}개가 빠져요`,choices:[...(meter?[]:[['meter','박자 고치기']]),['drop',`${count}개 빼고 ${meter?'바꾸기':'저장'}`],[null,'취소']],
    lines:[meter?`${patch.time_signature}로 바꾸면 마디보다 뒤에 있는 음은 남길 수 없어요.`:'박자표보다 뒤에 있는 음은 저장할 수 없어요.',
      el('ul',{className:'sc-lines'},...lines.map(text=>el('li',{textContent:text}))),'저장한 뒤에도 수정 이력에서 되돌릴 수 있어요.']});
  if(answer==='meter')openMeter();
  return answer==='drop'?send({...patch,drop_overflow:true}):false;
}
// Somebody saved first. Keep this change in hand until the player decides.
async function changedElsewhere(patch){
  const old=bar(),at=index,mine=changes(saved,draft),mineDraft=draft;
  await load(index,{keepTotal:true});
  const place=findBar(score.bars,old,at),target=place===null?null:score.bars[place];
  if(target&&mine.length&&sameHits(target.hits.map(cleanHit),mineDraft)){await show(place);return true;}
  const text=[...mine.map(c=>changeText(c,old)),patch.time_signature&&`박자 ${patch.time_signature}`,patch.bpm&&`빠르기 ${patch.bpm}`,
    patch.operation==='add'&&'마디 추가',patch.operation==='delete'&&'마디 삭제'].filter(Boolean);
  if(!text.length){message='다른 창에서 먼저 고쳐서 새 내용을 불러왔어요.';if(place!==null)await show(place);return false;}
  const answer=await ask({title:'다른 창에서 먼저 고쳤어요',lines:[`${at+1}마디에서 지금 고친 내용:`,el('ul',{className:'sc-lines'},...text.map(t=>el('li',{textContent:t}))),
    target?'새 악보에 이 내용을 다시 넣거나, 버리고 새 악보를 볼 수 있어요.':'새 악보에는 이 마디가 없어서 다시 넣을 수 없어요.'],
    choices:[...(target?[['again','내 수정을 다시 넣기']]:[]),['drop','버리고 새 악보 보기']]});
  if(place!==null)await show(place);
  if(answer==='drop'||!target)return false;
  draft=reapply(mine,saved);
  message=answer==='again'&&mine.length?'내 수정을 새 악보에 다시 넣었어요. 보고 저장해 주세요.':'';
  drawBar();
  if(answer!=='again')return false;
  const {hits:_,revision:__,measure,...rest}=patch;
  if(mine.length&&!rest.time_signature)return false;
  return send({...rest,...(measure===undefined?{}:{measure:place+1}),...(dirty()?{hits:draft}:{})});
}
// Returns true once the bar is safely stored and reloaded.
async function save(extra={},at=index){
  if(!await send({measure:index+1,...(dirty()?{hits:draft}:{}),...extra}))return false;
  await load(at,{keepTotal:true});return true;
}
async function approve(){
  const edited=dirty(),done=index,flagged=localReviews(score,bar()).length>0,next=nextReview(reviewIndexes(score),index);
  message='';
  if(edited||flagged){
    const text=edited?`${done+1}마디를 저장했어요.`:next===null?'확인할 마디를 모두 봤어요.':'';
    if(!await send({measure:done+1,reviewed:true,...(edited?{hits:draft}:{})}))return;
    message=text;
    await load(next??done,{keepTotal:true});
  }else if(next!==null)await show(next);
  message='';
}
// Many bars marked for one and the same reason, taken as read in one save.
async function passSame(){
  const reason=onlyReason(score,bar()),same=sameReason(score,reason);
  if(same.length<5)return; // Saving the open bar first may have changed the group.
  const answer=await ask({title:`${same.length}마디를 한꺼번에 넘길까요?`,lines:[explain(bar(),{reason}),
    el('p',{className:'sc-lines sc-numbers',textContent:numbersText(same)}),
    '음이 빠졌는지는 확인하지 않아요. 읽은 그대로 두고 확인 표시만 지워요.','수정 이력에서 한 번에 되돌릴 수 있어요.'],
    choices:[['pass',`${same.length}마디 넘기기`],[null,'취소']]});
  if(answer!=='pass')return;
  if(!await send({pass_measures:same.map(i=>i+1)}))return;
  message=`${same.length}마디를 넘겼어요.`;
  await load(nextReview(reviewIndexes(score).filter(i=>!same.includes(i)),index)??index,{keepTotal:true});message='';
}
async function finish(){
  const left=reviewIndexes(score),asked=questions().length;
  if(!state.confirmed&&(left.length||asked)){
    const answer=await ask({title:left.length?`확인할 마디가 ${left.length}개 남았어요`:`악기 질문이 ${asked}개 남았어요`,
      lines:[left.length?`${left.slice(0,12).map(i=>i+1).join(', ')}${left.length>12?` 외 ${left.length-12}개 마디`:'마디'}는 아직 원본과 비교하지 않았어요. 지금 확정하면 읽은 그대로 연습해요.`:'지금 확정하면 읽은 그대로 연습해요.',
        left.length&&asked?`악기 질문도 ${asked}개 남아 있어요.`:'나중에 고치고 다시 확정할 수 있어요.'],choices:[['confirm','확정하고 연습'],[null,left.length?'마저 확인하기':'돌아가기']]});
    if(answer!=='confirm')return;
  }
  try{state=await request(`/api/scores/${id}/confirm`,{revision:state.revision});}
  catch(error){
    if(error.status!==409)throw error;
    await load(index,{keepTotal:true});throw new Error('다른 창에서 먼저 고쳤어요. 새 내용을 불러왔으니 보고 다시 확정해 주세요.');
  }
  location.assign(`/live.html?job=${state.practice_job_id}`);
}
const goTo=at=>void run(()=>guard(()=>{message='';return show(at);}));

/* Meter */
function openMeter(){
  const b=bar(),meters=[...new Set([...METERS,...score.bars.map(x=>x.time_signature)])],hint=meterHint(b);
  $('meterTitle').textContent=`${index+1}마디 박자`;$('meterError').hidden=true;
  const radio=(name,value,checked,...content)=>el('label',{},el('input',{type:'radio',name,value,checked}),el('span',{},...content));
  $('meterChoices').replaceChildren(...meters.map(m=>radio('meter',m,m===b.time_signature,el('strong',{textContent:m}),
    (m===b.time_signature||m===hint)&&el('small',{textContent:m===b.time_signature?'지금':'추천'}))));
  const last=score.bars.length-1,until=signatureRange(score.bars,index,'until_change');
  const scopes=[['bar','이 마디만',[index,index]],['until_change','다음 박자 변화 전까지',until],['all','곡 전체',[0,last]]];
  $('meterScopes').replaceChildren(...scopes.map(([value,label,range])=>radio('scope',value,value==='bar',el('strong',{textContent:label}),el('small',{textContent:rangeText(range)}))));
  const chosen=()=>({meter:$('meterForm').elements.meter.value,scope:$('meterForm').elements.scope.value});
  const update=()=>{
    const {meter,scope}=chosen(),range=signatureRange(score.bars,index,scope),differs=score.bars.slice(range[0],range[1]+1).some(x=>x.time_signature!==meter);
    $('meterApply').disabled=!differs;
    $('meterApply').textContent=differs?`${rangeText(range).replace('만','')}를 ${meter}로 바꾸기`:'바꿀 박자를 골라 주세요';
  };
  $('meterForm').onchange=update;update();
  $('meterForm').onsubmit=event=>{
    event.preventDefault();
    if($('meterApply').disabled)return;
    const {meter,scope}=chosen(),range=signatureRange(score.bars,index,scope);
    void run(async()=>{
      const patch={measure:index+1,time_signature:meter,signature_scope:scope,...(dirty()?{hits:draft}:{})};
      try{
        if(!await send(patch))return;
      }catch(error){
        $('meterError').textContent=error.offline?'연결이 끊겨서 바꾸지 못했어요. 다시 눌러 주세요.':error.message;$('meterError').hidden=false;return;
      }
      $('meterSheet').close();
      message=`${rangeText(range).replace('만','')}를 ${meter}로 바꿨어요.`;
      await load(index,{keepTotal:true});message='';
    });
  };
  if(!$('meterSheet').open)$('meterSheet').showModal();
}
$('rvMeter').onclick=openMeter;

/* Other sheets */
$('rvGo').onclick=()=>{
  const draw=()=>{
    const flagged=new Set(reviewIndexes(score)),only=$('goFilter').getAttribute('aria-pressed')==='true';
    $('goFilter').hidden=!flagged.size;$('goFilter').textContent=`확인할 마디만 보기 (${flagged.size}개)`;
    $('goBars').replaceChildren(...score.bars.flatMap((b,i)=>only&&flagged.size&&!flagged.has(i)?[]:[el('button',{type:'button',className:'sc-bar',textContent:String(i+1),
      data:{flag:flagged.has(i)},aria:{label:`${i+1}마디${flagged.has(i)?' 확인 필요':''}`,...(i===index?{current:'true'}:{})},
      onclick:()=>{$('goSheet').close();if(i!==index)goTo(i);}})]));
  };
  $('goFilter').onclick=()=>{$('goFilter').setAttribute('aria-pressed',String($('goFilter').getAttribute('aria-pressed')!=='true'));draw();};
  $('goNumber').max=score.bars.length;$('goNumber').value=index+1;
  $('goForm').onsubmit=event=>{event.preventDefault();const at=Number($('goNumber').value)-1;$('goSheet').close();if(at!==index)goTo(at);};
  draw();$('goSheet').showModal();$('goBars').querySelector('[aria-current]')?.scrollIntoView({block:'center'});
};
$('rvPrevious').onclick=()=>goTo(index-1);
$('rvNext').onclick=()=>goTo(index+1);
$('rvAllRows').onclick=()=>{allRows=!allRows;drawGrid();};
$('rvClose').onclick=()=>void guard(leave);

function openTempo(){
  const varied=score.bars.some(b=>b.bpm!=null);
  $('tempoInput').value=score.bpm;$('tempoInput').disabled=$('tempoApply').disabled=varied;$('tempoError').hidden=true;
  $('tempoNote').textContent=varied?'중간에 빠르기가 바뀌는 악보라 여기서는 바꿀 수 없어요. 연습할 때 전체 빠르기는 조절할 수 있어요.':'악보 전체의 빠르기예요. 20~400 사이로 넣어 주세요.';
  $('tempoForm').onsubmit=event=>{
    event.preventDefault();
    const bpm=Number($('tempoInput').value);
    if(!(bpm>=20&&bpm<=400)){$('tempoError').textContent='20~400 사이의 숫자를 넣어 주세요';$('tempoError').hidden=false;return;}
    const cleared=localReviews(score,bar()).every(r=>/BPM/.test(r.reason));
    $('tempoSheet').close();
    void run(async()=>{if(await save({bpm,...(cleared?{reviewed:true}:{})})){message=`빠르기를 ${bpm}로 바꿨어요.`;drawBar();message='';}});
  };
  $('tempoSheet').showModal();
}
function openHistory(){
  const list=[...state.history].reverse();
  $('historyList').replaceChildren(...list.map((h,i)=>el('div',{className:'sc-version'},
    el('p',{},el('strong',{textContent:h.action}),el('span',{textContent:timeText(h.at)+(i===0?' · 지금':'')})),
    i>0&&el('button',{type:'button',className:'btn',textContent:i===1?'마지막 저장 취소':'이때로 되돌리기',aria:{label:`${h.action}, ${timeText(h.at)} 상태로 되돌리기`},
      onclick:()=>{$('historySheet').close();void run(()=>guard(async()=>{
        await request(`/api/scores/${id}/restore`,{revision:h.revision});
        message='되돌렸어요.';await load(index,{keepTotal:true});message='';
      }));}}))));
  $('historySheet').showModal();
}
async function resize(operation){
  if(operation==='delete'){
    const answer=await ask({title:`${index+1}마디를 지울까요?`,danger:true,choices:[['delete','마디 지우기'],[null,'취소']],lines:['뒤에 있는 마디가 하나씩 앞으로 당겨져요. 수정 이력에서 되돌릴 수 있어요.']});
    if(answer!=='delete')return;
  }
  if(!await send({measure:index+1,operation}))return;
  message=operation==='add'?`${index+2}마디를 넣었어요. 박자는 앞 마디와 같아요.`:'마디를 지웠어요.';
  await load(operation==='add'?index+1:Math.max(0,index-1),{keepTotal:true});message='';
}
$('rvMore').onclick=()=>{
  if(!score)return;
  const item=(label,note,fn)=>el('button',{type:'button',className:'sc-item',onclick:()=>{$('scoreMenu').close();fn();}},el('span',{textContent:label}),note&&el('small',{textContent:note}));
  const left=reviewIndexes(score).length,safe=fn=>()=>void run(()=>guard(fn));
  $('scoreMenuTitle').textContent=state.title;
  $('scoreMenuItems').replaceChildren(...[
    item(state.confirmed?'연습하기':'확정하고 연습',left?`확인할 마디 ${left}개 남음`:'',safe(finish)),
    item('수정 이력과 되돌리기',`${state.history.length}번 저장`,openHistory),
    item('빠르기',`${Number(score.bpm.toFixed(1))} BPM`,openTempo),
    item('뒤에 마디 넣기','',safe(()=>resize('add'))),
    score.bars.length>1&&item('이 마디 지우기','',safe(()=>resize('delete'))),
    score.questions?.length&&item('악기 해석',questions().length?`질문 ${questions().length}개 남음`:'답한 내용 보기',safe(()=>drawKit())),
    item('악기 약자 보기',labels?'켜짐':'꺼짐',()=>{labels=!labels;void drawPictures();}),
    item('이름 바꾸기','',async()=>{const title=await renameScore(row());if(title!=null){state.title=title;document.title=`${title} · drumscribe`;$('rvName').textContent=title;}}),
    row().versions&&item('이전 버전',`${row().versions}개`,()=>void run(()=>showVersions(row(),{open:href=>void guard(()=>location.assign(href)),
      changed:async()=>{state=await request(`/api/scores/${id}`);drawActions();}}))),
    state.practice_job_id&&el('a',{className:'sc-item',href:`/api/jobs/${state.practice_job_id}/midi`,download:''},el('span',{textContent:'MIDI 파일 받기'}),el('small',{textContent:'마지막 확정본'})),
    item('악보 지우기','',safe(async()=>{if(await removeScore(row())){draft=saved;leave();}}))
  ].filter(Boolean));
  $('scoreMenu').showModal();
};

/* Whole-score questions come before the bars. */
const CHOICES={...NAMES,cue_size:'작은 머리',normal_size:'보통 크기',from_text:'지시가 적힌 자리부터 열기',whole_chord:'같은 기둥 전체',upper_head:'위쪽 머리만',reentry:'다시 나올 때 닫기',
  as_read:'지금 읽은 대로',silence:'쉰 뒤에 닫기',fill:'필인 마디에서 닫기',section:'다음 단락에서 끝내기',persistent:'다음 지시까지 이어 가기'};
function drawKit(){
  const list=score.questions??[],open=questions();
  $('rvBar').hidden=$('rvTools').hidden=$('rvReason').hidden=true;$('rvKit').hidden=false;$('rvBody').scrollTop=0;
  $('rvTitle').textContent='악기 해석';$('rvName').textContent=state.title;
  $('rvCount').textContent=open.length?`마디를 보기 전에 ${open.length}가지만 골라 주세요`:'모두 답했어요';
  $('rvKit').replaceChildren(...[...open,...list.filter(q=>q.answer)].map(q=>{
    const scope=q.affected_measures??[...new Set(score.bars.filter(b=>b.review.some(r=>r.question===q.id)).map(b=>b.source_measure))];
    const box=el('fieldset',{className:'rv-question'},el('legend',{textContent:q.prompt}));
    if(q.example)box.append(example(q.example));
    box.append(q.answer?el('p',{className:'rv-answer',textContent:`고른 답: ${CHOICES[q.answer]??q.answer}`}):
      el('div',{className:'sc-scopes'},...q.choices.map(name=>el('label',{},el('input',{type:'radio',name:q.id,value:name,checked:name===q.default}),
        el('span',{},el('strong',{textContent:CHOICES[name]??name}),name===q.default&&el('small',{textContent:'지금 읽은 값'}))))));
    if(q.review_measures?.length)box.append(el('p',{className:'sc-hint',textContent:`${q.review_reason??'확인이 필요한 마디'} ${q.review_measures.join(', ')}마디`}));
    if(scope.length)box.append(el('details',{},el('summary',{textContent:`바뀌는 마디 ${scope.length}개`}),el('p',{className:'sc-hint',textContent:scope.join(', ')})));
    return box;
  }));
  const toBars=()=>void run(()=>{kitLater=true;const left=reviewIndexes(score);return show(left.includes(index)||!left.length?index:left[0]);});
  $('rvSecond').hidden=!open.length;$('rvSecond').textContent='나중에';$('rvSecond').setAttribute('aria-label','나중에 답하고 마디부터 보기');$('rvSecond').onclick=toBars;
  $('rvPrimary').textContent=open.length?'이대로 하고 마디 확인':'마디 보기';
  $('rvPrimary').onclick=open.length?()=>void run(async()=>{
    const answers=Object.fromEntries(open.map(q=>[q.id,$('rvKit').querySelector(`input[name="${CSS.escape(q.id)}"]:checked`).value]));
    try{await request(`/api/scores/${id}/kit`,{revision:state.revision,answers});}
    catch(error){if(error.status===409){await load();throw new Error('다른 창에서 먼저 고쳤어요. 새 내용을 불러왔으니 다시 골라 주세요.');}throw error;}
    kitLater=true;await load();
  }):toBars;
}
function example({page:number,xy,staff}){
  const canvas=el('canvas',{width:480,height:300,className:'rv-example'});canvas.setAttribute('role','img');canvas.setAttribute('aria-label','PDF에서 이 음표가 있는 자리');
  void pageImage(number).then(image=>{
    if(!image)return;
    const scale=image.naturalWidth/score.pages[number-1].width,space=(staff[3]-staff[1])/4,height=space*8,width=height*1.6;
    canvas.getContext('2d').drawImage(image,(xy[0]-width/2)*scale,(staff[1]-space*2.5)*scale,width*scale,height*scale,0,0,480,300);
  });
  return canvas;
}

// On a phone lying down the reason fits beside the title, which leaves room for the grid.
const lying=matchMedia('(max-height: 499px)');
function placeReason(){lying.matches?$('rvName').before($('rvReason')):$('rvBar').prepend($('rvReason'));}
lying.addEventListener('change',placeReason);placeReason();

startLibrary(target=>openReview(target));
route();
