// The chosen score with every bar tinted by how its tempo went.
// Drawn a few lines at a time, only near what is on screen, so a long score never holds the page up.
import {barStates} from './beat-report.mjs?v=round-b3';
import {request} from './edition.mjs?v=round-w1';

const LINES=4; // lines drawn together
const HOLD=4000; // following waits this long after the player scrolls by hand
const ORDER=['divisions','key','time','staves','part-symbol','instruments','clef','staff-details','transpose'];

let library;
export function engraver(){
  return library??=new Promise((resolve,reject)=>{
    const script=document.createElement('script');
    script.src=new URL('./vendor/opensheetmusicdisplay.min.js?v=20261120focus',import.meta.url);
    script.onload=()=>resolve(window.opensheetmusicdisplay);
    script.onerror=()=>{library=undefined;script.remove();reject(new Error('악보를 그리는 도구를 불러오지 못했어요'));};
    document.head.append(script);
  });
}

export function parseScore(text){
  const xml=new DOMParser().parseFromString(text,'application/xml');
  for(const words of xml.querySelectorAll('direction words'))words.closest('direction').remove();
  return xml;
}

// The score as it was when the take was analysed, or why it cannot be shown.
export async function loadScore(score){
  if(!score.score_id)return {reason:'예전에 저장한 기록이라 악보는 볼 수 없어요.'};
  const url=`/api/jobs/${score.score_id}`,changed={reason:'그 뒤에 악보가 바뀌었어요. 마디 지도만 보여 드려요.'};
  const response=await request(url,{cache:'no-store'});
  if(response.status===404)return {reason:'악보가 지워졌어요. 마디 지도만 보여 드려요.'};
  if(!response.ok)throw new Error('악보를 불러오지 못했어요');
  const job=await response.json();
  if(job.status!=='done'||(job.revision??null)!==(score.score_revision??null))return changed;
  const file=await request(url+'/score.musicxml',{cache:'no-store'});
  if(!file.ok)throw new Error('악보를 불러오지 못했어요');
  const xml=parseScore(await file.text());
  if(xml.querySelectorAll('part > measure').length!==score.bar_count)return changed;
  await engraver();
  return {xml};
}

export function createScoreView(pane,{onPick,onFail,states=barStates}){
  let xml=null,measures=[],inherited=[],chunks=[],width=0,run=0,perLine=2,lineHeight=110;
  let playing=null,picked=null,heldUntil=0,looked=0,ownScroll=null,wanted=new Set(),working=false;

  const observer=new IntersectionObserver(entries=>{
    for(const entry of entries){
      const chunk=chunks[Number(entry.target.dataset.chunk)];
      if(!chunk||chunk.host!==entry.target)continue;
      if(entry.isIntersecting&&!chunk.drawn)wanted.add(chunk);else wanted.delete(chunk);
    }
    void work();
  },{root:pane,rootMargin:'100% 0px'});

  async function work(){
    if(working)return;
    working=true;
    try{
      while(wanted.size){
        const [chunk]=wanted;wanted.delete(chunk);
        await draw(chunk);
        await new Promise(resolve=>setTimeout(resolve)); // let taps and the playhead through
      }
    }finally{working=false;}
  }

  // The bars of one chunk as a score of their own, with the clef and meter in force there.
  function slice(chunk){
    const doc=xml.cloneNode(true),part=doc.querySelector('part'),all=[...part.children].filter(m=>m.tagName==='measure');
    all.forEach((m,i)=>{if(i<chunk.first||i>chunk.last)m.remove();});
    const first=all[chunk.first],own=first.querySelector(':scope > attributes');
    if(chunk.first){
      const attributes=doc.createElement('attributes');
      for(const name of ORDER)for(const node of inherited[chunk.first].get(name)??[])attributes.append(doc.importNode(node,true));
      if(!own?.querySelector('time'))attributes.querySelector('time')?.setAttribute('print-object','no');
      own?.remove();first.prepend(attributes);
    }
    if(chunk.last<all.length-1){
      // Otherwise every chunk would end with the double line that closes a score.
      const last=all[chunk.last];
      if(!last.querySelector(':scope > barline[location=right]')){
        const line=doc.createElement('barline'),style=doc.createElement('bar-style');
        line.setAttribute('location','right');style.textContent='regular';line.append(style);last.append(line);
      }
    }
    return doc;
  }

  function draw(chunk){return chunk.drawing??=render(chunk);}
  async function render(chunk){
    const mine=run;
    try{
      const paper=document.createElement('div');paper.className='score-paper';
      const osmd=new window.opensheetmusicdisplay.OpenSheetMusicDisplay(chunk.host.appendChild(paper),{autoResize:false,backend:'svg',
        drawTitle:false,drawPartNames:false,drawComposer:false,drawMeasureNumbers:false,drawMetronomeMarks:false,followCursor:false,newSystemFromXML:false});
      const rules=osmd.EngravingRules;
      rules.AutoGenerateMultipleRestMeasuresFromRestMeasures=false;
      rules.RenderXMeasuresPerLineAkaSystem=perLine;
      rules.StretchLastSystemLine=(chunk.last-chunk.first+1)%perLine===0;
      rules.PageTopMargin=4;rules.PageBottomMargin=0;rules.PageLeftMargin=1;rules.PageRightMargin=1;
      rules.MinimumDistanceBetweenSystems=2;rules.MinSkyBottomDistBetweenSystems=3.5; // room for the bar's number and mark
      await osmd.load(slice(chunk));
      if(mine!==run)return;
      osmd.Zoom=width<500?.72:width<900?.84:1; // loading sets it back to 1
      osmd.render();
      const layer=document.createElement('div');layer.className='score-bars';
      chunk.rows=new Map();const boxes=[];
      osmd.GraphicSheet.MeasureList.forEach(([measure],index)=>{
        const stave=measure?.stave,row=measures[chunk.first+index];if(!stave||!row)return;
        const zoom=osmd.Zoom,top=stave.getYForLine(0)*zoom,bottom=stave.getYForLine(4)*zoom;
        const box={top:Math.max(0,top-46*zoom-14),height:bottom-top+80*zoom+14};
        chunk.rows.set(row.bar,box);boxes.push([row,{left:stave.x*zoom,width:stave.width*zoom},box]);
      });
      // A line ends where the next begins.
      const tops=[...new Set(boxes.map(([,,box])=>box.top))].sort((a,b)=>a-b);
      for(const [row,across,box] of boxes){
        box.height=Math.min(box.height,(tops[tops.indexOf(box.top)+1]??Infinity)-box.top);
        layer.append(bar(row,{...across,...box}));
      }
      const before=chunk.host.offsetHeight,above=chunk.host.offsetTop+before<=pane.scrollTop;
      chunk.host.prepend(layer);
      chunk.host.style.minHeight='';chunk.drawn=true;observer.unobserve(chunk.host);
      const after=chunk.host.offsetHeight;
      if(above&&after!==before)scrollTo(pane.scrollTop+after-before);
      const lines=Math.ceil((chunk.last-chunk.first+1)/perLine);
      if(chunk===chunks[0]&&lines===LINES&&after!==chunk.estimate){
        lineHeight=after/lines;
        for(const other of chunks)if(!other.drawn&&!other.drawing)estimate(other);
      }
      point();
    }catch(error){
      if(mine!==run)return;
      console.warn(error);clear();onFail();
    }
  }

  function bar(row,box){
    const button=document.createElement('button'),mark=document.createElement('span'),[symbol,label]=states[row.state];
    button.type='button';button.className=`score-bar state-${row.state}`;button.dataset.bar=row.bar;
    button.setAttribute('aria-label',`${row.bar}마디 ${label}`);
    mark.className='score-bar-mark';mark.textContent=symbol?`${row.bar} ${symbol}`:row.bar;
    for(const [name,value] of Object.entries(box))button.style[name]=`${value}px`;
    button.append(mark);button.onclick=()=>onPick(row.bar);
    return button;
  }

  function estimate(chunk){
    chunk.estimate=Math.round(Math.ceil((chunk.last-chunk.first+1)/perLine)*lineHeight);
    chunk.host.style.minHeight=`${chunk.estimate}px`;
  }

  function layout(){
    run++;observer.disconnect();wanted.clear();chunks=[];
    width=pane.clientWidth;perLine=width<620?2:4;
    const size=perLine*LINES,hosts=[];
    for(let first=0;first<measures.length;first+=size){
      const host=document.createElement('div');host.className='score-chunk';host.dataset.chunk=chunks.length;
      const chunk={first,last:Math.min(first+size,measures.length)-1,host,drawn:false};
      estimate(chunk);chunks.push(chunk);hosts.push(host);
    }
    pane.replaceChildren(...hosts);
    for(const host of hosts)observer.observe(host);
  }

  const chunkOf=number=>chunks.find(chunk=>number-1>=chunk.first&&number-1<=chunk.last);
  function scrollTo(top){pane.scrollTop=top;ownScroll=pane.scrollTop;}
  function point(){
    for(const [name,number] of [['now',playing],['picked',picked]]){
      for(const old of pane.querySelectorAll(`.score-bar.${name}`))if(Number(old.dataset.bar)!==number)old.classList.remove(name);
      if(number!=null)pane.querySelector(`.score-bar[data-bar="${number}"]`)?.classList.add(name);
    }
  }
  // Brings a bar's line into the upper part of the pane; `lazy` leaves it when it is already comfortable to read.
  async function reveal(number,lazy=false){
    const chunk=chunkOf(number),mine=run;if(!chunk)return;
    if(!chunk.drawn){wanted.delete(chunk);await draw(chunk);}
    if(mine!==run||lazy&&(playing!==number||performance.now()<heldUntil))return;
    const row=chunk.rows?.get(number);if(!row)return;
    const top=chunk.host.offsetTop+row.top,view=pane.clientHeight;
    if(lazy&&top>=pane.scrollTop&&top+row.height<=pane.scrollTop+view*(view>2.5*row.height?.75:1))return;
    scrollTo(Math.max(0,top-Math.min(view*.2,row.height)));
  }

  const hold=()=>{heldUntil=performance.now()+HOLD;};
  for(const type of ['touchstart','touchmove','wheel'])pane.addEventListener(type,hold,{passive:true});
  pane.addEventListener('scroll',()=>{
    if(ownScroll!==null&&Math.abs(pane.scrollTop-ownScroll)<2)return;
    ownScroll=null;hold();
  },{passive:true});
  new ResizeObserver(()=>{
    if(!xml||!pane.clientWidth||pane.clientWidth===width)return;
    const keep=playing??picked??chunks.find(chunk=>chunk.host.offsetTop+chunk.host.offsetHeight>pane.scrollTop)?.first+1;
    layout();void reveal(keep);
  }).observe(pane);

  function clear(){run++;xml=null;chunks=[];playing=picked=null;wanted.clear();observer.disconnect();pane.replaceChildren();}
  return {
    clear,
    get ready(){return xml!==null;},
    show(document_,rows){
      clear();xml=document_;measures=rows;heldUntil=0;ownScroll=null;
      // What each bar inherits: the latest of every attribute written up to it.
      let known=new Map();
      inherited=[...xml.querySelectorAll('part > measure')].map(measure=>{
        const own=measure.querySelector(':scope > attributes');
        if(own){known=new Map(known);for(const name of new Set([...own.children].map(c=>c.tagName)))known.set(name,[...own.children].filter(c=>c.tagName===name));}
        return known;
      });
      layout();
    },
    pick(number,{scroll=false}={}){picked=number;point();if(scroll&&number!=null)void reveal(number);},
    play(number){playing=number;point();},
    reveal(number){if(number>perLine)void reveal(number);},
    // Called every frame; looking a few times a second is enough.
    follow(){
      const now=performance.now();
      if(playing==null||now<heldUntil||now-looked<200)return;
      looked=now;void reveal(playing,true);
    },
    resume(){heldUntil=0;}
  };
}
