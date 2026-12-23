// The drum kit seen from the drummer's seat. It shows what the score says to play, never what was heard.
import {INSTRUMENTS,hitLayer} from './drum-voices.mjs?v=round-k1';

const STRENGTH=['ghost','normal','accent'],PEAK=[.42,.74,1];
const HOLD=.035,FADE=.17; // seconds
const HATS={closed_hat:'closed',open_hat:'open',pedal_hat:'pedal'};
export const NAMES={crash:'크래시',splash:'스플래시',china:'차이나',ride:'라이드',ride_bell:'라이드 벨',
  closed_hat:'하이햇',open_hat:'열린 하이햇',pedal_hat:'페달 하이햇',snare:'스네어',side_stick:'림',
  high_tom:'스몰 탐',mid_tom:'미들 탐',floor_tom:'플로어 탐',kick:'킥'};

const timelines=new WeakMap();
function timeline(events){
  let list=timelines.get(events);
  if(!list){
    list=events.filter(hit=>INSTRUMENTS.includes(hit.instrument))
      .map(hit=>({at:hit.grid_tick+(hit.subtick??0)/2,name:hit.instrument,layer:hitLayer(hit)}))
      .sort((a,b)=>a.at-b.at);
    timelines.set(events,list);
  }
  return list;
}

// Pure: the same position always gives the same picture, so seek, pause and loop need no memory.
// Only hits with start <= position < end count.
export function kitState(events,tick,secondsPerTick,start=0,end=Infinity){
  const state={lit:{},now:[],next:[],hat:'closed'};
  if(tick==null||!Number.isFinite(tick)||!(secondsPerTick>0))return state;
  const list=timeline(events);
  let low=0,high=list.length;
  while(low<high){const mid=(low+high)>>1;if(list[mid].at<=tick+1e-6)low=mid+1;else high=mid;}
  for(let i=low;i<list.length&&list[i].at<end;i++){
    const hit=list[i];
    if(hit.at<start)continue;
    if(state.next.length&&hit.at>state.nextAt+1e-6)break;
    state.nextAt=hit.at;if(!state.next.includes(hit.name))state.next.push(hit.name);
  }
  delete state.nextAt;
  let latest=null,hat=null;
  for(let i=low-1;i>=0&&list[i].at>=start;i--){
    const hit=list[i],age=Math.max(0,(tick-hit.at)*secondsPerTick);
    if(hit.at>=end)continue;
    if(!hat&&HATS[hit.name]){hat=HATS[hit.name];state.hat=hat;}
    if(age>=FADE){if(hat)break;continue;}
    const level=PEAK[hit.layer]*Math.min(1,(FADE-age)/(FADE-HOLD));
    if(!state.lit[hit.name]||level>state.lit[hit.name].level)state.lit[hit.name]={level,age,strength:STRENGTH[hit.layer]};
    latest??=hit.at;
    if(hit.at>latest-1e-6&&!state.now.includes(hit.name))state.now.push(hit.name);
  }
  const order=Object.keys(NAMES);
  state.now.sort((a,b)=>order.indexOf(a)-order.indexOf(b));
  return state;
}

// ---- drawing ----
const f=v=>+v.toFixed(1);
const ellipse=(cx,cy,rx,ry,attrs)=>`<ellipse cx="${f(cx)}" cy="${f(cy)}" rx="${f(rx)}" ry="${f(ry)}" ${attrs}/>`;
const ring=(cx,cy,rx,ry)=>`M${f(cx-rx)} ${f(cy)}a${f(rx)} ${f(ry)} 0 1 0 ${f(2*rx)} 0a${f(rx)} ${f(ry)} 0 1 0 ${f(-2*rx)} 0Z`;
const label=(x,y,text,name)=>{
  const w=[...text].reduce((n,c)=>n+(c===' '?4:13),12);
  return `<g class="kit-label" data-x="${f(x)}" data-y="${f(y)}"${name?` data-label="${name}"`:''}><rect x="${f(x-w/2)}" y="${f(y-10)}" width="${w}" height="19" rx="9.5"/><text x="${f(x)}" y="${f(y+4)}">${text}</text></g>`;
};
// Light-up layers for one instrument: a filled glow with a halo, and the faint dashed "next" rim.
function lamp(name,cx,cy,rx,ry,{glow,halo,next}={}){
  return `<g data-lamp="${name}">
    <path class="kit-halo" d="${halo??ring(cx,cy,rx+6,ry+5)}" style="opacity:0;transform-origin:${cx}px ${cy}px"/>
    <path class="kit-glow" d="${glow??ring(cx,cy,rx,ry)}" fill-rule="evenodd" style="opacity:0"/>
    <path class="kit-next" d="${next??ring(cx,cy,rx+4,ry+3.5)}" style="opacity:0"/></g>`;
}
// A shelled drum: chrome lugs on a lacquered shell, two hoops and a coated head.
function drum(cx,cy,rx,ry,depth){
  const shell=`M${cx-rx} ${cy}V${cy+depth}A${rx} ${ry} 0 0 0 ${cx+rx} ${cy+depth}V${cy}Z`;
  const lugs=[-.82,-.42,0,.42,.82].map(u=>{
    const x=cx+u*rx,y=cy+ry*Math.sqrt(1-u*u),w=Math.max(2.4,5.2*Math.sqrt(1-u*u*.7));
    return `<path d="M${f(x)} ${f(y+2)}v${depth-4}" class="kit-rod"/><rect x="${f(x-w/2)}" y="${f(y+depth*.26)}" width="${f(w)}" height="${f(depth*.46)}" rx="2" class="kit-lug"/>`;
  }).join('');
  return `${ellipse(cx,cy+depth+7,rx*1.02,ry*.9,'class="kit-shadow"')}<path d="${shell}" fill="url(#kitShell)"/>
    <path d="M${cx-rx} ${cy+depth}A${rx} ${ry} 0 0 0 ${cx+rx} ${cy+depth}" class="kit-hoop"/>${lugs}
    ${ellipse(cx,cy,rx,ry,'fill="url(#kitChrome)"')}${ellipse(cx,cy,rx-3.5,ry-2.8,'fill="#565d66"')}
    ${ellipse(cx,cy,rx-5,ry-4,'fill="url(#kitHead)"')}${ellipse(cx,cy,rx-10,ry-8,'fill="none" stroke="#c9c6bb" stroke-width=".8"')}`;
}
// A lathed cymbal with bell, wing nut and a bright edge.
function cymbal(cx,cy,rx,ry,bell=.24){
  const grooves=[.9,.79,.67,.55,.43,.33].map((k,i)=>ellipse(cx,cy,rx*k,ry*k,`class="kit-groove" stroke-opacity="${i%2?.28:.5}"`)).join('');
  return `${ellipse(cx,cy+2.4,rx,ry,'fill="#6d5524"')}${ellipse(cx,cy,rx,ry,'fill="url(#kitBrass)"')}${grooves}
    <path d="M${f(cx-rx*.72)} ${f(cy-ry*.62)}L${cx} ${cy}L${f(cx-rx*.3)} ${f(cy-ry*.93)}Z" class="kit-sheen"/>
    <path d="M${f(cx+rx*.72)} ${f(cy+ry*.62)}L${cx} ${cy}L${f(cx+rx*.3)} ${f(cy+ry*.93)}Z" class="kit-sheen"/>
    ${ellipse(cx,cy,rx*bell,ry*bell,'fill="url(#kitBell)" stroke="#7c6228" stroke-width=".8"')}
    ${ellipse(cx,cy-1,3.6,2.3,'fill="#3a4049"')}<path d="M${cx} ${cy-1}v-5" class="kit-rod"/>`;
}
const stand=(x,top,foot,spread=16)=>
  `<path d="M${x} ${top}V${foot-12}" class="kit-pole"/><path d="M${x} ${foot-22}L${x-spread} ${foot}M${x} ${foot-22}L${x+spread} ${foot}M${x} ${foot-22}v18" class="kit-leg"/>
   <rect x="${x-3.5}" y="${f((top+foot)/2)}" width="7" height="6" rx="2" class="kit-lug"/>`;
const stops=list=>list.map(([offset,color])=>`<stop offset="${offset}" stop-color="${color}"/>`).join('');

const ART=`<svg viewBox="2 14 438 268" aria-hidden="true" focusable="false"><defs>
<linearGradient id="kitShell" x1="0" x2="1">${stops([[0,'#3b1712'],[.22,'#8f3424'],[.36,'#c25a3d'],[.55,'#8a2f21'],[1,'#35130f']])}</linearGradient>
<linearGradient id="kitChrome" x1="0" y1="0" x2="1" y2="1">${stops([[0,'#f6f7f9'],[.3,'#9aa1aa'],[.55,'#e4e7eb'],[1,'#6b727c']])}</linearGradient>
<radialGradient id="kitHead" cx=".42" cy=".36" r=".8">${stops([[0,'#fbfaf5'],[.65,'#e8e5da'],[1,'#c4c0b3']])}</radialGradient>
<radialGradient id="kitBrass" cx=".42" cy=".4" r=".7">${stops([[0,'#e2c479'],[.45,'#b8934a'],[.75,'#cdaa5e'],[1,'#8a6c2c']])}</radialGradient>
<radialGradient id="kitBell" cx=".38" cy=".3" r=".8">${stops([[0,'#f6e2a8'],[1,'#98772f']])}</radialGradient></defs>
<ellipse cx="220" cy="238" rx="214" ry="42" class="kit-rug"/>

<g data-part="china" class="kit-extra">${stand(350,44,150,10)}
 <g transform="rotate(9 350 43)">${cymbal(350,43,42,14,.3)}${ellipse(350,42,43,14.4,'fill="none" stroke="#ecd9a0" stroke-width="2.6"')}${ellipse(350,43,34,11,'fill="none" stroke="#7c6228" stroke-width="1.6"')}</g>
 ${lamp('china',350,43,44,15)}</g>
<g data-part="crash">${stand(78,74,232)}<g transform="rotate(-10 78 72)">${cymbal(78,72,58,21)}${lamp('crash',78,72,58,21)}</g></g>

<g data-part="kick">
 ${ellipse(222,246,78,13,'class="kit-shadow"')}
 ${ellipse(222,172,68,64,'fill="url(#kitShell)"')}
 <path d="M160 196l-16 48M284 196l16 48" class="kit-leg"/>
 ${ellipse(222,186,68,64,'fill="url(#kitChrome)"')}${ellipse(222,186,63,59,'fill="#2a2f36"')}${ellipse(222,186,58,54.5,'fill="url(#kitHead)"')}
 ${[30,75,105,150,210,255,285,330].map(a=>`<circle cx="${f(222+65.5*Math.cos(a*Math.PI/180))}" cy="${f(186+61.5*Math.sin(a*Math.PI/180))}" r="3.2" class="kit-lug"/>`).join('')}
 <circle cx="222" cy="206" r="13" fill="#d9d5c8" stroke="#a9a598"/>
 <path d="M222 251V213" class="kit-pole"/><ellipse cx="222" cy="209" rx="8" ry="9" fill="#efede6" stroke="#6b727c" stroke-width="1.5"/>
 <path d="M211 250h22l6 27h-34Z" fill="url(#kitChrome)"/><path d="M212 257h20M211 263h22M209 269h25" class="kit-groove"/>
 ${lamp('kick',222,186,58,54.5)}</g>

<g data-part="high_tom"><path d="M208 130L180 110" class="kit-pole"/>${drum(178,86,40,26,30)}${lamp('high_tom',178,86,40,26)}</g>
<g data-part="mid_tom"><path d="M236 130L266 112" class="kit-pole"/>${drum(269,88,44,28,33)}${lamp('mid_tom',269,88,44,28)}</g>
<g data-part="splash" class="kit-extra"><path d="M128 110V34" class="kit-pole"/><g transform="rotate(-6 132 30)">${cymbal(132,30,31,11,.3)}${lamp('splash',132,30,31,11)}</g></g>

<g data-part="floor_tom"><path d="M290 200l-6 66M386 200l6 66M352 232l4 42" class="kit-pole"/>${drum(337,184,52,32,48)}${lamp('floor_tom',337,184,52,32)}</g>
<g data-part="ride">${stand(400,128,262,18)}<g transform="rotate(9 377 124)">${cymbal(377,124,60,29,.28)}
 ${lamp('ride',377,124,60,29,{glow:ring(377,124,60,29)+ring(377,124,19,10)})}
 ${lamp('ride_bell',377,124,17,8.5,{halo:ring(377,124,24,13),next:ring(377,124,20,11)})}</g></g>

<g data-part="hat">${stand(48,150,268,18)}
 <path d="M50 262l22 -3 5 13 -24 3Z" fill="url(#kitChrome)"/><path class="kit-pedal" d="M46 258l30 -5 7 20 -33 5Z" style="opacity:0"/>
 <g transform="rotate(-3 50 152)">${cymbal(50,156,45,13,.22)}</g>
 <g class="kit-hat-top" transform="rotate(-3 50 152)">${cymbal(50,150,45,13,.26)}</g>
 <g class="kit-hat-lamps">${lamp('closed_hat',50,152,45,15)}${lamp('open_hat',50,151,45,22,{glow:ring(50,136,45,13)+ring(50,156,45,13)})}</g>
 ${lamp('pedal_hat',63,265,20,10)}</g>

<g data-part="snare">${stand(130,206,268,22)}${drum(129,180,49,29,23)}
 ${lamp('snare',129,180,49,29)}
 <g class="kit-stick" style="opacity:0"><path d="M84 169L176 196" stroke="#e9c58a" stroke-width="5.5" stroke-linecap="round"/><path d="M84 169l7 2" stroke="#fbe9c4" stroke-width="8" stroke-linecap="round"/></g>
 ${lamp('side_stick',129,180,49,29,{glow:ring(129,180,50,30)+ring(129,180,40,22),halo:ring(129,180,54,33)})}</g>

${label(76,106,'크래시','crash')}${label(132,46,'스플래시','splash')}${label(350,66,'차이나','china')}
${label(178,86,'스몰 탐','high_tom')}${label(269,88,'미들 탐','mid_tom')}${label(337,184,'플로어 탐','floor_tom')}
${label(401,150,'라이드','ride')}${label(129,181,'스네어','snare')}${label(252,226,'킥','kick')}${label(58,182,'하이햇 닫힘','hat')}
</svg>`;

// Draws the kit into host and changes only what differs from the last frame.
export function createKitView(host){
  host.innerHTML=`<p class="kit-now"><span>악보</span><strong>—</strong></p>${ART}`;
  const $=selector=>host.querySelector(selector);
  const lamps=Object.fromEntries(INSTRUMENTS.map(name=>{
    const group=$(`[data-lamp="${name}"]`);
    return [name,{halo:group.querySelector('.kit-halo'),glow:group.querySelector('.kit-glow'),next:group.querySelector('.kit-next')}];
  }));
  const still=matchMedia('(prefers-reduced-motion: reduce)');
  const readout=$('.kit-now strong'),stick=$('.kit-stick'),pedal=$('.kit-pedal'),hatText=$('[data-label="hat"] text'),
    hatTop=$('.kit-hat-top'),hat=$('[data-part="hat"]'),snareText=$('[data-label="snare"] text'),rideText=$('[data-label="ride"] text');
  const written=new Map();
  function put(node,key,value,apply){
    let seen=written.get(node);if(!seen)written.set(node,seen={});
    if(seen[key]===value)return;seen[key]=value;apply(value);
  }
  const style=(node,key,value)=>put(node,key,value,v=>{node.style[key]=v;});
  const attribute=(node,key,value)=>put(node,key,value,v=>node.setAttribute(key,v));
  const text=(node,value)=>put(node,'text',value,v=>{node.textContent=v;});
  let events=[];
  // Names never shrink below about 11 CSS px: enlarge them on a small kit, drop them on a tiny one.
  const drawing=$('svg');
  new ResizeObserver(()=>{
    const {width,height}=drawing.getBoundingClientRect(),shrink=Math.min(width/438,height/268);
    if(!shrink)return;
    const k=Math.max(1,11/(13*shrink));
    drawing.classList.toggle('kit-small',k>1.3);
    for(const node of host.querySelectorAll('.kit-label')){
      const {x,y}=node.dataset;
      node.setAttribute('transform',`translate(${x} ${y}) scale(${k.toFixed(3)}) translate(${-x} ${-y})`);
    }
  }).observe(drawing);
  function show(state){
    for(const [name,lamp] of Object.entries(lamps)){
      const on=state.lit[name],level=on?on.level.toFixed(2):'0';
      style(lamp.glow,'opacity',level);style(lamp.halo,'opacity',level);
      style(lamp.halo,'transform',!on||still.matches?'none':`scale(${(1+Math.min(on.age,.17)*.55).toFixed(2)})`);
      style(lamp.next,'opacity',!on&&state.next.includes(name)?'1':'0');
      attribute(lamp.glow,'data-strength',on?on.strength:'');
    }
    style(stick,'opacity',state.lit.side_stick?'1':'0');
    style(pedal,'opacity',state.lit.pedal_hat?state.lit.pedal_hat.level.toFixed(2):'0');
    attribute(hat,'data-hat',state.hat);
    attribute(hatTop,'transform',state.hat==='open'?'translate(0 -14) rotate(-9 50 150)':'rotate(-3 50 152)');
    text(hatText,'하이햇 '+{closed:'닫힘',open:'열림',pedal:'페달'}[state.hat]);
    text(snareText,state.lit.side_stick?'스네어 림':'스네어');
    text(rideText,state.lit.ride_bell?'라이드 벨':'라이드');
    text(readout,state.now.map(name=>NAMES[name]).join(' + ')||'—');
  }
  const off=()=>show(kitState([],null,0));
  return {
    load(list){
      events=list;
      for(const name of ['china','splash']){
        const used=list.some(hit=>hit.instrument===name);
        for(const node of [$(`[data-part="${name}"]`),$(`[data-label="${name}"]`)])node.style.display=used?'':'none';
      }
      off();
    },
    update(tick,secondsPerTick,start,end){show(kitState(events,tick,secondsPerTick,start,end));},
    off
  };
}
