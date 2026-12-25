// The bar map: a row of small cells, one per bar, or one per few bars in a long score.
// `info` maps each state to [symbol, label], the worst first; `limit` is the most cells to show.
export const range=(first,last)=>first===last?`${first}마디`:`${first}~${last}마디`;

export function createMeasureMap({cells,scale,legend,info,limit=64}){
  const severity=Object.keys(info);
  let mapped=[],columns=0,group=1;
  const element=(name,className,text)=>{
    const node=document.createElement(name);
    if(className)node.className=className;
    if(text!=null)node.textContent=text;
    return node;
  };
  const columnsThatFit=()=>cells.clientWidth<300?8:16;
  function render(measures){
    mapped=measures;group=1;
    while(Math.ceil(measures.length/group)>limit)group*=2;
    const counts={};
    columns=columnsThatFit();
    cells.style.setProperty('--columns',columns);
    cells.replaceChildren();
    for(const measure of measures)counts[measure.state]=(counts[measure.state]??0)+1;
    for(let offset=0;offset<measures.length;offset+=group){
      const span=measures.slice(offset,offset+group);
      if(offset/group%columns===0)cells.append(element('span','result-row-number',span[0].bar));
      const worst=severity.find(state=>span.some(measure=>measure.state===state));
      const [symbol,label]=info[worst];
      const cell=element('span',`result-cell state-${worst}`,symbol);
      cell.title=`${range(span[0].bar,span.at(-1).bar)} · ${label}`;
      cell.dataset.bar=span.find(measure=>measure.state===worst).bar;
      cells.append(cell);
    }
    const present=severity.filter(state=>counts[state]);
    cells.setAttribute('aria-label',`한 칸은 ${group}마디. `+present
      .map(state=>`${info[state][1]} ${counts[state]}마디`).join(', '));
    scale.textContent=`한 칸 = ${group}마디`;
    legend.replaceChildren(...present.map(state=>{
      const [symbol,label]=info[state],key=element('span','');
      key.append(element('i',`result-cell state-${state}`,symbol),label);
      return key;
    }));
  }
  new ResizeObserver(()=>{
    if(mapped.length&&cells.clientWidth&&columnsThatFit()!==columns){render(mapped);marks();}
  }).observe(cells);
  // Bars pointed out on the map: {class name: bar or null}.
  let marked={};
  function marks(){
    const list=cells.querySelectorAll('.result-cell');
    for(const [name,bar] of Object.entries(marked)){
      const at=bar==null?-1:Math.floor(mapped.findIndex(measure=>measure.bar===bar)/group);
      list.forEach((cell,index)=>cell.classList.toggle(name,index===at));
    }
  }
  return {
    render(measures){marked={};render(measures);},
    mark(name,bar){marked[name]=bar;marks();}
  };
}
