// ROUND-K1 screenshots (idle and mid-hit) with layout measures, synthetic score only. Run from the repo root.
import {mkdirSync,writeFileSync} from 'node:fs';
import {OUT,server,chrome,stopAll} from './round_k1_cdp.mjs';

export const JOB='0000000000000000000000000000c1c1';
export const SIZES=[[393,852],[852,393],[1180,820]];
export const MEASURE=`(()=>{
  const box=e=>e.getBoundingClientRect(),pane=box(document.querySelector('.score-scroll')),dock=box(liveControls);
  const buttons=[...document.querySelectorAll('#liveControls button,#liveControls label.btn,#scoreFocus,#kitToggle,.tabs a')]
    .filter(e=>box(e).width>0);
  const covered=buttons.filter(e=>{const r=box(e),top=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
    return r.bottom>innerHeight+.5||r.right>innerWidth+.5||!(e===top||e.contains(top));}).map(e=>e.id||e.textContent.trim());
  const kit=box(drumKit);
  return {overflow:document.documentElement.scrollWidth-document.documentElement.clientWidth,covered,
    scoreHeight:Math.round(Math.min(pane.bottom,dock.top,innerHeight)-pane.top),
    scorePercent:+(100*(Math.min(pane.bottom,dock.top,innerHeight)-pane.top)/innerHeight).toFixed(1),
    scoreWidth:Math.round(pane.width),
    spill:[...document.querySelectorAll('#liveControls .btn')].filter(e=>e.scrollWidth>e.clientWidth+.5).map(e=>e.id||e.textContent.trim()),
    labelPx:(()=>{const t=document.querySelector('#kitArt .kit-label text');return t&&t.getClientRects().length?+(13*t.getScreenCTM().a).toFixed(1):0;})(),kit:[kit.left,kit.top,kit.width,kit.height].map(Math.round),dockTop:Math.round(dock.top)};
})()`;
export async function open(b,url,[width,height],scale=2){
  await b.send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:scale,mobile:true});
  await b.go('about:blank');
  await b.go(url+'/live.html?job='+JOB);
  await b.wait("!!document.querySelector('.bar-targets button')&&!liveControls.disabled");
}
// Listen from the top and freeze the audio clock just after the given tick.
export async function playTo(b,tick){
  await b.js("liveLead.value=0;liveListen.click()");
  await b.wait('liveTest.running');
  await b.js(`new Promise(done=>{const f=()=>{const s=liveTelemetry.cursorSamples.at(-1);
    if(s&&s.tick>=${tick})liveTest.context.suspend().then(done);else requestAnimationFrame(f);};f();})`);
  await b.sleep(400);
}
export async function shot(b,path){
  const png=await b.send('Page.captureScreenshot',{format:'png'});
  writeFileSync(path,Buffer.from(png.data,'base64'));
}

if(process.argv[1].endsWith('round_k1_shots.mjs'))try{
  mkdirSync(OUT+'/shots',{recursive:true});
  const url=await server(8840),b=await chrome();
  const report={};
  for(const size of SIZES){
    const name=size.join('x');
    await open(b,url,size);
    await b.js('document.fonts.ready.then(()=>new Promise(r=>setTimeout(r,500)))');
    report[name+'-idle']=await b.js(MEASURE);
    await shot(b,`${OUT}/shots/${name}-idle.png`);
    // bar 4: crash and kick together with china next; bar 4 again: off-grid tom after a snare.
    for(const [label,tick] of [['hit',48.15],['tom',58.55]]){
      await open(b,url,size);
      await playTo(b,tick);
      report[`${name}-${label}`]={...await b.js(MEASURE),now:await b.js("drumKit.querySelector('.kit-now strong').textContent"),
        tick:await b.js('liveTelemetry.cursorSamples.at(-1).tick.toFixed(2)')};
      await shot(b,`${OUT}/shots/${name}-${label}.png`);
      await b.js('liveStop.click()');
    }
  }
  report.exceptions=b.exceptions;
  console.log(JSON.stringify(report,null,0).replaceAll('},','},\n'));
  await b.close();
}finally{await stopAll();}
