// What the tempo check screens show, worked out without the DOM.
export const MAX_SECONDS=598;
export const clockText=seconds=>{const s=Math.max(0,Math.floor(seconds));return `${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}`;};

// Capture blocks [{time,samples}] placed on one timeline from the first block.
export function joinBlocks(blocks,sampleRate){
  if(!blocks.length)return new Float32Array(0);
  const base=blocks[0].time,at=b=>Math.max(0,Math.round((b.time-base)*sampleRate));
  const out=new Float32Array(Math.max(...blocks.map(b=>at(b)+b.samples.length)));
  for(const block of blocks)out.set(block.samples,at(block));
  return out;
}

// 16-bit mono WAV.
export function encodeWav(samples,sampleRate){
  const view=new DataView(new ArrayBuffer(44+samples.length*2));
  const text=(at,word)=>{for(let i=0;i<word.length;i++)view.setUint8(at+i,word.charCodeAt(i));};
  text(0,'RIFF');view.setUint32(4,36+samples.length*2,true);text(8,'WAVE');text(12,'fmt ');
  view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);view.setUint32(24,sampleRate,true);
  view.setUint32(28,sampleRate*2,true);view.setUint16(32,2,true);view.setUint16(34,16,true);text(36,'data');view.setUint32(40,samples.length*2,true);
  for(let i=0;i<samples.length;i++){const v=Math.max(-1,Math.min(1,samples[i]));view.setInt16(44+i*2,v<0?v*32768:v*32767,true);}
  return view.buffer;
}

// Loudness of a block as 0..1 over a 54 dB range.
export function level(samples){
  let sum=0;for(const v of samples)sum+=v*v;
  const db=10*Math.log10(sum/Math.max(1,samples.length)+1e-12);
  return Math.max(0,Math.min(1,(db+60)/54));
}

export const farFromTarget=result=>Boolean(result.target)&&Math.abs(result.bpm_average/result.target-1)>.15;

export function startText(result){
  const counted=result.count_in?.count||0;
  return `시작 ${clockText(result.start_time??0)} · ${counted?`하이햇 ${counted}번 세고 시작했어요`:'처음부터 연주예요'}`;
}

// Enough of a result to show it again later, without sound.
export function compactReport(result,limit=600){
  const rows=result.curve||[],step=Math.max(1,Math.ceil(rows.length/limit));
  const kept=rows.filter((row,i)=>i%step===0||i===rows.length-1||rows[i-1]?.segment!==row.segment)
    .map(({time,bpm,segment,ref})=>({time,bpm,segment,...ref===undefined?{}:{ref}}));
  const keys=['state','message','target','reference','reference_kind','bpm_average','start_time','count_in','keep','even','trend','spots','habits','score'];
  return {...Object.fromEntries(keys.map(k=>[k,result[k]??null])),curve:kept};
}

export function logEntry(result,title){
  return {screen:'beat',kind:'analysis',title:title||'악보 없이',target_bpm:result.target||null,bpm_average:result.bpm_average,
    keep_ratio:result.keep.ratio,even_ms:result.even.ms,even_label:result.even.label,trend_label:result.trend.label,
    spots:result.spots.map(s=>s.label),report:compactReport(result)};
}

const nice=span=>[1,2,5,10,20,50].find(step=>span/step<=5)||100;

// Where to draw the pace line, the target band and the shaky spots.
export function chart(result,width,height){
  const rows=result.curve,left=38,right=8,top=12,bottom=24;
  const begin=rows[0].time,end=Math.max(rows.at(-1).time,begin+1);
  const reference=row=>row.ref??result.reference;
  let low=Math.min(...rows.map(r=>Math.min(r.bpm,reference(r)*.96))),high=Math.max(...rows.map(r=>Math.max(r.bpm,reference(r)*1.04)));
  const pad=(high-low)*.08;low-=pad;high+=pad;
  const x=time=>left+(Math.max(begin,Math.min(end,time))-begin)/(end-begin)*(width-left-right);
  const y=bpm=>top+(high-bpm)/(high-low)*(height-top-bottom);
  const time=px=>begin+Math.max(0,Math.min(1,(px-left)/(width-left-right)))*(end-begin);
  const point=(a,b)=>`${a.toFixed(1)},${b.toFixed(1)}`;
  const segments=[...new Set(rows.map(r=>r.segment))].map(n=>rows.filter(r=>r.segment===n));
  const lines=segments.map(part=>part.map(r=>point(x(r.time),y(r.bpm))).join(' '));
  const bands=segments.map(part=>[...part.map(r=>point(x(r.time),y(reference(r)*1.02))),
    ...part.slice().reverse().map(r=>point(x(r.time),y(reference(r)*.98)))].join(' '));
  const spots=(result.spots||[]).map(s=>({x:x(s.start),width:Math.max(3,x(s.end)-x(s.start)),direction:s.direction}));
  const step=nice(high-low),ticks=[];
  for(let v=Math.ceil(low/step)*step;v<=high;v+=step)ticks.push({bpm:v,y:y(v)});
  return {lines,bands,spots,ticks,x,y,time,begin,end,left,right,top,bottom};
}
