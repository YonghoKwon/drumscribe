import assert from 'node:assert/strict';
import {INSTRUMENTS,renderBank} from '../frontend/drum-voices.mjs';
import {analyze} from './round_k1_analyze.mjs';

const rate=44100,cymbals=['closed_hat','pedal_hat','open_hat','ride','crash','china','splash'];
const failures=[],m={};
const gate=(ok,text)=>{if(!ok)failures.push(text);};
const correlation=(x,y)=>{let xy=0,xx=0,yy=0;for(let i=0;i<x.length;i++){xy+=x[i]*y[i];xx+=x[i]*x[i];yy+=y[i]*y[i];}return xy/Math.sqrt(xx*yy);};
let worstCorr=0,worstGap=0,worstAttack=0;
for(const name of INSTRUMENTS){
  const bank=renderBank(name,rate),again=renderBank(name,rate);
  m[name]=bank.map((takes,layer)=>takes.map((samples,v)=>{
    assert.deepEqual(samples,again[layer][v],'S1 determinism '+name);
    assert.ok(samples.every(x=>Number.isFinite(x)&&Math.abs(x)<=1),'S1 range '+name);
    return analyze(samples,rate);
  }));
  assert.ok(bank.every(takes=>takes.length>=(name==='snare'||name==='closed_hat'?3:2)),'takes '+name);
  bank.forEach((takes,layer)=>takes.forEach((x,i)=>takes.slice(i+1).forEach((y,k)=>{
    const corr=correlation(x,y),gap=Math.abs(10*Math.log10(m[name][layer][i].energy/m[name][layer][i+1+k].energy));
    worstCorr=Math.max(worstCorr,corr);worstGap=Math.max(worstGap,gap);
    gate(corr<.98&&gap<=1.5,`S4 variants ${name} ${layer} corr ${corr.toFixed(3)} gap ${gap.toFixed(2)}dB`);
  })));
  for(let v=0;v<bank[0].length;v++)for(const layer of [1,2]){
    const soft=m[name][layer-1][v],hard=m[name][layer][v];
    gate(hard.centroid>soft.centroid&&hard.loud>soft.loud,`S4 ${name} layer ${layer} centroid ${soft.centroid.toFixed(0)}->${hard.centroid.toFixed(0)} loud ${soft.loud.toFixed(1)}->${hard.loud.toFixed(1)}`);
  }
  for(const a of m[name].flat()){worstAttack=Math.max(worstAttack,a.a25);gate(a.a25<=.005,`S5 ${name} ${(a.a25*1000).toFixed(1)}ms`);}
}
const range=(name,pick)=>{const v=m[name].flat().map(pick);return [Math.min(...v),Math.max(...v)];};
const text=([a,b],d=0)=>a.toFixed(d)+'-'+b.toFixed(d);
const fund=Object.fromEntries(['kick','snare','high_tom','mid_tom','floor_tom'].map(n=>[n,range(n,a=>a.fund)]));
gate(fund.kick[0]>=45&&fund.kick[1]<=70,'S2 kick '+text(fund.kick));
gate(fund.snare[0]>=160&&fund.snare[1]<=240,'S2 snare '+text(fund.snare));
gate(fund.high_tom[0]>fund.mid_tom[1]&&fund.mid_tom[0]>fund.floor_tom[1],'S2 tom order');
const crash=range('crash',a=>a.t40),closed=range('closed_hat',a=>a.t40),open=range('open_hat',a=>a.t40);
gate(crash[0]>=1.5,'S2 crash '+text(crash,2));
gate(closed[1]<=.2,'S2 closed hat '+text(closed,2));
gate(open[0]>=3*closed[1],'S2 open hat '+text(open,2));
const tops=cymbals.map(n=>[n,range(n,a=>a.top*100)[1]]);
for(const [name,top] of tops)gate(top<=10,`S3 ${name} ${top.toFixed(1)}%`);
console.log('S2 fundamental Hz',Object.entries(fund).map(([n,v])=>n+' '+text(v)).join(', '));
console.log('S2 -40dB s: crash',text(crash,2),'closed',text(closed,2),'open',text(open,2));
console.log('S3 strongest component % (worst strength/take):',tops.map(([n,v])=>n+' '+v.toFixed(1)).join(', '),'(ride_bell excluded:',range('ride_bell',a=>a.top*100)[1].toFixed(1)+')');
console.log('S4 worst variant correlation',worstCorr.toFixed(3),'worst variant level gap dB',worstGap.toFixed(3));
for(const name of INSTRUMENTS)console.log('S4',name.padEnd(11),'centroid',m[name].map(l=>l[0].centroid.toFixed(0)).join('<'),'dB',m[name].map(l=>l[0].loud.toFixed(1)).join('<'));
console.log('S5 slowest 25% attack ms',(worstAttack*1000).toFixed(2));
assert.deepEqual(failures,[]);
console.log('PASS round_k1_sound_test');
