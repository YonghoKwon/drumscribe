const $=id=>document.getElementById(id);
const range=(first,last)=>first===last?`${first}마디`:`${first}~${last}마디`;
const bpm=value=>Number.isFinite(value)?Number(value.toFixed(1)).toString():'—';
const stateInfo={
  missed:['○','안 침'],late:['▼','늦음'],early:['▲','빠름'],unclear:['','판단 어려움'],
  ok:['','맞음'],rest:['·','쉼'],not_played:['','안 친 구간']
};
const severity=Object.keys(stateInfo);
const families={kick:'킥',snare:'스네어',tom:'탐',hat:'하이햇',cymbal:'심벌',other:'타악기'};

function element(tag,name,text){
  const node=document.createElement(tag);
  if(name)node.className=name;
  if(text!=null)node.textContent=text;
  return node;
}

let mapped=[],mapColumns=0;
const columnsThatFit=()=>$('resultCells').clientWidth<300?8:16;

function renderMeasureMap(measures){
  mapped=measures;
  $('resultMap').hidden=false;
  let group=1;
  while(Math.ceil(measures.length/group)>64)group*=2;
  const cells=$('resultCells'),counts={};
  mapColumns=columnsThatFit();
  cells.style.setProperty('--columns',mapColumns);
  cells.replaceChildren();
  for(const measure of measures)counts[measure.state]=(counts[measure.state]??0)+1;
  for(let offset=0;offset<measures.length;offset+=group){
    const span=measures.slice(offset,offset+group);
    if(offset/group%mapColumns===0)cells.append(element('span','result-row-number',span[0].bar));
    const worst=severity.find(state=>span.some(measure=>measure.state===state));
    const [symbol,label]=stateInfo[worst];
    const cell=element('span',`result-cell state-${worst}`,symbol);
    cell.title=`${range(span[0].bar,span.at(-1).bar)} · ${label}`;
    cells.append(cell);
  }
  const present=severity.filter(state=>counts[state]);
  cells.setAttribute('aria-label',`한 칸은 ${group}마디. `+present
    .map(state=>`${stateInfo[state][1]} ${counts[state]}마디`).join(', '));
  $('resultScale').textContent=`한 칸 = ${group}마디`;
  $('resultLegend').replaceChildren(...present.map(state=>{
    const [symbol,label]=stateInfo[state],key=element('span','');
    key.append(element('i',`result-cell state-${state}`,symbol),label);
    return key;
  }));
}
new ResizeObserver(()=>{
  if(!$('resultMap').hidden&&$('resultCells').clientWidth&&columnsThatFit()!==mapColumns)renderMeasureMap(mapped);
}).observe($('resultCells'));

function showTitle(title){
  $('resultTitle').textContent=$('resultTitle').title=title||'연주 점검';
}

export function clearResultView(title){
  showTitle(title);
  for(const id of ['resultRange','resultPlayed','resultExcluded'])$(id).textContent='';
  for(const id of ['resultStats','resultMap','resultRecommendations','resultDetails','resultDetailContent'])$(id).hidden=true;
  $('resultDetails').setAttribute('aria-expanded','false');
  $('resultDetails').textContent='자세히';
  $('liveFinal').className='';
  $('resultDetailStats').replaceChildren();
  $('practiceOutcome').classList.remove('result-final','details-open');
}

// The quick figures stand in until the analysis replaces them, and are never recorded.
export function renderProvisional(summary){
  const {hits,ok_ratio:ratio}=summary;
  const figure=element('strong','',hits?Math.round(ratio*100)+'%':'—');
  const text=element('span','',hits?`박자에 맞음 · 타격 ${hits}개`:'들린 타격이 없어요');
  $('liveFinal').className='result-provisional';
  $('liveFinal').replaceChildren(element('b','','임시'),figure,text,
    element('p','','빠른 표시라서 정밀 점검 결과와 다를 수 있어요.'));
  $('liveFinal').hidden=false;
}

export function renderReport(result,title){
  const report=result.report;
  $('practiceOutcome').classList.add('result-final');
  showTitle(title);
  $('resultRange').textContent=`${range(report.start_bar,report.end_bar)} · 연주\u00a0${bpm(result.played_bpm)}\u00a0BPM · 목표\u00a0${bpm(report.target_bpm)}\u00a0BPM`;
  $('resultPlayed').textContent=report.ended_early?`${report.last_played_bar}마디까지 쳤어요`:'';
  $('liveFinal').className='';
  $('liveFinal').replaceChildren(element('h2','result-conclusion',report.headline),element('p','result-focus',report.focus));
  // Rounded down so that 94.9% never reads as the 95% of a better conclusion.
  const accuracy=report.ok_ratio==null?'—':Math.floor(report.ok_ratio*100+1e-9)+'%';
  const stats=[['accuracy',accuracy,'맞은 비율'],...report.top_issues.map(status=>{
    const [symbol,label]=stateInfo[status];
    return [status,report.counts[status],label,symbol];
  })];
  $('resultStats').replaceChildren(...stats.map(([status,value,label,symbol])=>{
    const node=element('div',`result-stat stat-${status}`),figure=element('strong');
    if(symbol){
      const shape=element('i','',symbol);
      shape.setAttribute('aria-hidden','true');
      figure.append(shape,' ');
    }
    figure.append(String(value));
    node.append(figure,element('span','',label));
    return node;
  }));
  $('resultStats').hidden=false;
  $('resultExcluded').textContent=report.excluded_measures?
    `판단하기 어려운 ${report.excluded_measures}마디는 비율에서 뺐어요`:'';
  renderMeasureMap(report.measures);
  $('resultRecommendations').hidden=!report.cards.length;
  $('resultDetails').hidden=false;
}

function tempoChart(result){
  const visible=result.measures.filter(row=>Number.isFinite(row.bpm));
  if(!visible.length)return null;
  const section=element('section','result-detail-group');
  section.append(element('h3','','마디별 빠르기'));
  const goal=result.report.target_bpm;
  const values=visible.map(row=>row.bpm);
  const low=Math.min(goal,...values)-2,high=Math.max(goal,...values)+2;
  const first=result.measures[0].index,last=result.measures.at(-1).index;
  const x=index=>4+(index-first)*292/Math.max(1,last-first);
  const y=value=>6+(high-value)*78/(high-low);
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 300 90');
  svg.setAttribute('preserveAspectRatio','none');
  svg.setAttribute('role','img');
  const span=`${bpm(Math.min(...values))}~${bpm(Math.max(...values))} BPM`;
  svg.setAttribute('aria-label',`목표 ${bpm(goal)} BPM, 연주 ${span}`);
  const line=(name,d)=>{
    const path=document.createElementNS(svg.namespaceURI,'path');
    path.setAttribute('class',name);path.setAttribute('d',d);
    svg.append(path);
  };
  line('result-tempo-goal',`M4 ${y(goal)}H296`);
  let path='',previous=-2;
  for(const row of visible){
    const horizontal=x(row.index),vertical=y(row.bpm);
    path+=row.index===previous+1?`L${horizontal} ${vertical}`:`M${horizontal} ${vertical}l.01 0`;
    previous=row.index;
  }
  line('result-tempo-line',path);
  const axis=element('div','result-axis');
  axis.append(element('span','',`${first+1}마디`),element('span','',`${last+1}마디`));
  section.append(svg,axis,element('p','',`점선은 목표 ${bpm(goal)} BPM · 마디마다 ${span}`));
  return section;
}

const milliseconds=value=>value==null?'—':`${Math.abs(Math.round(value))}ms`;

export function renderDetails(result,silent){
  const {summary}=result;
  const group=element('section','result-detail-group'),table=element('table','result-instruments');
  const head=table.createTHead().insertRow();
  for(const label of ['악기','맞음','빠름','늦음','안 침','평균 차이']){
    const column=element('th','',label);
    column.scope='col';head.append(column);
  }
  const body=table.createTBody();
  for(const [family,values] of Object.entries(summary.by_family??{})){
    const line=body.insertRow(),header=element('th','',families[family]||'타악기');
    header.scope='row';line.append(header);
    for(const value of [values.ok,values.early,values.late,values.missed])line.insertCell().textContent=value;
    const offset=Math.round(values.bias_ms??0);
    line.insertCell().textContent=milliseconds(values.bias_ms)+(offset?offset<0?' 빠름':' 늦음':'');
  }
  const label=element('h3','','악기별 결과');
  label.id='resultInstrumentsLabel';
  table.setAttribute('aria-labelledby',label.id);
  group.append(label,table);
  const facts=element('dl','result-extra');
  const rows=[
    ['더 침',`${summary.extra??result.extras?.length??0}개`],
    ['박자와의 평균 차이',milliseconds(summary.mean_abs_offset_ms)],
    ['클릭 끊김 구간 맞음',silent==null?'해당 없음':`${Math.round(silent*100)}%`]
  ];
  for(const [name,value] of rows){
    const row=element('div','');
    row.append(element('dt','',name),element('dd','',value));
    facts.append(row);
  }
  $('resultDetailStats').replaceChildren(...[group,tempoChart(result),facts].filter(Boolean));
}
