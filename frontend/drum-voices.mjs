// Acoustic drum voices as plain Float32Array samples: no Web Audio, fixed seeds, same input same waveform.
export const INSTRUMENTS=['kick','snare','side_stick','high_tom','mid_tom','floor_tom',
  'closed_hat','pedal_hat','open_hat','ride','ride_bell','crash','china','splash'];
// Alternate takes per strength: more for the voices that repeat in quick eighths and sixteenths.
export const variants=name=>name==='snare'||name.endsWith('_hat')?3:2;

// 0 ghost, 1 normal, 2 accent. Shared with the kit picture so light and sound agree.
export function hitLayer(hit){
  const velocity=hit.velocity??80;
  return hit.ghost||velocity<48?0:hit.accent||velocity>=106||hit.articulations?.some(a=>['accent','strong-accent','^'].includes(a))?2:1;
}

export function random(seed){
  let a=seed>>>0;
  return ()=>{
    a=(a+0x6D2B79F5)>>>0;
    let t=Math.imul(a^(a>>>15),1|a);
    t=(t+Math.imul(t^(t>>>7),61|t))^t;
    return ((t^(t>>>14))>>>0)/4294967296;
  };
}
const seedOf=(name,variant)=>[...name].reduce((h,c)=>Math.imul(h^c.charCodeAt(0),16777619),2166136261)+variant*7919;

// Ideal circular membrane overtones.
const MEMBRANE=[1,1.59,2.14,2.30,2.65,2.92,3.16,3.50,3.60,4.06];
const drums={
  // f0, ring time, pitch drop, drop time, overtone level, noise band, noise level, noise time, length
  kick:      {f:48, tau:.052, bend:1.1, drop:.016, over:.34, band:[1800,5200], noise:2.2, ntau:.0045,length:.40},
  high_tom:  {f:172,tau:.11, bend:.22, drop:.030, over:.62, band:[900,6000],  noise:.85, ntau:.011, length:.55},
  mid_tom:   {f:128,tau:.14, bend:.22, drop:.034, over:.62, band:[800,5200],  noise:.85, ntau:.012, length:.70},
  floor_tom: {f:88, tau:.19, bend:.20, drop:.040, over:.60, band:[650,4500],  noise:.85, ntau:.013, length:.90}
};

function filter(data,rate,type,freq,q=.707,boost=0){
  const w=2*Math.PI*Math.min(freq,rate*.45)/rate,c=Math.cos(w),alpha=Math.sin(w)/(2*q),gain=Math.pow(10,boost/40);
  let b0,b1,b2,a0=1+alpha,a1=-2*c,a2=1-alpha;
  if(type==='high'){b0=(1+c)/2;b1=-(1+c);b2=b0;}
  else if(type==='low'){b0=(1-c)/2;b1=1-c;b2=b0;}
  else{b0=1+alpha*gain;b1=-2*c;b2=1-alpha*gain;a0=1+alpha/gain;a2=1-alpha/gain;}
  let x1=0,x2=0,y1=0,y2=0;
  for(let i=0;i<data.length;i++){
    const x=data[i],y=(b0*x+b1*x1+b2*x2-a1*y1-a2*y2)/a0;
    x2=x1;x1=x;y2=y1;y1=y;data[i]=y;
  }
  return data;
}

function noiseInto(out,rate,rng,[low,high],amp,tau,delay=0,attack=.0004){
  const hp=Math.exp(-2*Math.PI*low/rate),lp=Math.exp(-2*Math.PI*Math.min(high,rate*.45)/rate);
  let x1=0,h1=0,h2=0,g1=0,l1=0,l2=0;
  const start=Math.round(delay*rate),end=Math.min(out.length,start+Math.ceil(tau*9*rate));
  const fall=Math.exp(-1/(tau*rate));let env=amp;
  for(let i=start;i<end;i++){
    const x=rng()*2-1;
    h1=hp*(h1+x-x1);x1=x;h2=hp*(h2+h1-g1);g1=h1;
    l1=h2+lp*(l1-h2);l2=l1+lp*(l2-l1);
    out[i]+=l2*env*Math.min(1,(i-start+1)/(attack*rate));
    env*=fall;
  }
}

// One decaying partial, run as a two-pole resonator and dropped once inaudible.
function partial(out,rate,freq,amp,tau,phase){
  if(freq>=rate*.46)return;
  const w=2*Math.PI*freq/rate,r=Math.exp(-1/(tau*rate));
  const a=2*r*Math.cos(w),b=r*r;
  const end=Math.min(out.length,Math.ceil(tau*rate*Math.log(Math.max(2,amp/2e-5))));
  let y2=amp*Math.sin(phase),y1=amp*r*Math.sin(w+phase);
  if(end>0)out[0]+=y2;
  if(end>1)out[1]+=y1;
  for(let i=2;i<end;i++){const y=a*y1-b*y2;out[i]+=y;y2=y1;y1=y;}
}

function drum(name,layer,variant,rate){
  const d=drums[name],rng=random(seedOf(name,variant));
  const out=new Float32Array(Math.ceil(d.length*rate));
  const tune=1+(variant?.017:-.008)+(rng()-.5)*.006;
  const hard=[.35,1,1.7][layer];
  MEMBRANE.forEach((ratio,k)=>{
    const amp=k?d.over*hard*Math.pow(ratio,-1.3)*(.7+.6*rng()):1;
    const tau=d.tau*[.72,1,1.12][layer]/(1+1.3*(ratio-1));
    const freq=d.f*tune*ratio*(k?1+(rng()-.5)*.02:1);
    let phase=k?rng()*.8:0;
    const fall=Math.exp(-1/(tau*rate)),settle=Math.exp(-1/(d.drop*rate));
    let env=amp,bend=d.bend*[.45,1,1.35][layer];
    const step=2*Math.PI*freq/rate;
    const end=Math.min(out.length,Math.ceil(tau*rate*9));
    for(let i=0;i<end;i++){
      out[i]+=env*Math.sin(phase);
      phase+=step*(1+bend);env*=fall;bend*=settle;
    }
  });
  noiseInto(out,rate,rng,[d.band[0],d.band[1]*[.65,1,1.45][layer]],d.noise*[.35,1,1.8][layer],d.ntau);
  if(name==='kick')partial(out,rate,108*tune,.24*hard,.045,0);
  // The tick of stick or beater on the head.
  noiseInto(out,rate,rng,[2200,7000],(name==='kick'?.9:.6)*[.3,1,1.5][layer],name==='kick'?.0025:.004);
  return out;
}

// Snare: stick crack, a modest shell, and the wires rattling against the lower head.
function snare(layer,variant,rate){
  const rng=random(seedOf('snare',variant)),out=new Float32Array(Math.ceil(.34*rate));
  const tune=[1,1.014,.988][variant]+(rng()-.5)*.004,pick=list=>list[layer];
  [[200,1.9,.040],[334,.62,.028],[478,.30,.020],[622,.16,.016]].forEach(([f,amp,tau],k)=>
    partial(out,rate,f*tune,amp*pick([.45,1,1.15]),tau*pick([.75,1,1.08]),k?rng()*6:.3));
  noiseInto(out,rate,rng,[2600,11000],pick([.1,1.9,3.0]),.0028,0,.0001);
  // A slight rim ring belongs to the accent.
  [[408,.34,.070],[1160,.30,.060],[2490,.22,.040],[3720,.12,.028]].forEach(([f,amp,tau])=>
    partial(out,rate,f*tune*(1+(rng()-.5)*.01),amp*pick([0,.12,1]),tau,rng()*6));
  const wires=new Float32Array(out.length);
  for(let i=0;i<wires.length;i++)wires[i]=rng()*2-1;
  filter(wires,rate,'high',pick([1900,2000,2200]));
  filter(wires,rate,'low',pick([5000,6800,7600]));
  filter(wires,rate,'peak',pick([2300,2800,3200]),.8,4);
  const tau=pick([.032,.042,.047]),attack=pick([.005,.0009,.0007]),amp=pick([.9,1.75,2.0]);
  for(let i=0;i<wires.length;i++){
    const t=i/rate,buzz=.72+.28*Math.abs(Math.sin(Math.PI*190*tune*t+.4));
    out[i]+=wires[i]*amp*buzz*Math.min(1,(t+1/rate)/attack)*(.72*Math.exp(-t/tau)+.28*Math.exp(-t/(tau*1.45)));
  }
  return out;
}

// Hi-hats are two thin plates: nearly all dense hiss, with no pitch to hear.
const hats={
  closed_hat:{length:.24,low:5400,high:12500,tau:.031,stick:1},
  pedal_hat: {length:.20,low:3200,high:9500, tau:.024,stick:0},
  open_hat:  {length:1.25,low:4300,high:11800,tau:.27, stick:.7}
};
function hat(name,layer,variant,rate){
  const h=hats[name],rng=random(seedOf(name,variant)),out=new Float32Array(Math.ceil(h.length*rate));
  const shade=[.82,1,1.12][layer];
  const hiss=(low,high,peaks)=>{
    const data=new Float32Array(out.length);
    for(let i=0;i<data.length;i++)data[i]=rng()*2-1;
    filter(data,rate,'high',low,.8);filter(data,rate,'high',low*.85,.6);filter(data,rate,'low',high);
    for(const [f,q,db] of peaks)filter(data,rate,'peak',f*(1+(rng()-.5)*.08),q,db);
    return data;
  };
  const top=hiss(h.low*shade,h.high*Math.min(1,shade),[[7600,2,5],[10200,2.5,3]]);
  const body=hiss(h.low*.5,h.low*1.3,[[4300,1.5,3]]);
  // The open plates chatter against each other: an irregular flutter on the wash.
  const rattle=name==='open_hat'?filter(Float32Array.from({length:out.length},()=>rng()*2-1),rate,'low',70):null;
  for(let i=0;i<out.length;i++){
    const t=i/rate;
    let env,low;
    if(name==='open_hat'){
      const flutter=1+Math.max(-.6,Math.min(.9,rattle[i]*9));
      env=(.55*Math.exp(-t/.045)+.45*Math.exp(-t/h.tau))*flutter;
      low=1.7*(.6*Math.exp(-t/.03)+.4*Math.exp(-t/(h.tau*.8)));
    }else{
      const close=name==='pedal_hat'&&t>.007?Math.exp(-(t-.007)/h.tau):0;
      env=Math.exp(-t/h.tau)*(name==='pedal_hat'?.7:1)+.8*close;
      low=(name==='pedal_hat'?.9:.55)*env;
    }
    const rise=Math.min(1,(t+1/rate)/(name==='pedal_hat'?.0025:.0003));
    out[i]=(top[i]*env+body[i]*low)*rise;
  }
  if(h.stick)noiseInto(out,rate,rng,[3500,9000],h.stick*[.5,1.4,2.2][layer],.0016,0,.0001);
  return out;
}

function sideStick(layer,variant,rate){
  const rng=random(seedOf('side_stick',variant)),out=new Float32Array(Math.ceil(.16*rate));
  const tune=variant?1.035:.985,hard=[.5,1,1.5][layer];
  // Low shell knock under the dry click of wood on rim.
  [[236,.75,.030],[417,.8,.026],[655,.6,.022],[910,.9,.018],[1790,.65*hard,.012],[2720,.45*hard,.009],[4350,.3*hard,.006]]
    .forEach(([f,amp,tau])=>partial(out,rate,f*tune*(1+(rng()-.5)*.02),amp,tau,rng()*.6+.6));
  noiseInto(out,rate,rng,[1500,8000+2500*layer],3.4*hard,.0045);
  noiseInto(out,rate,rng,[350,1400],.8,.016);
  return out;
}

// Cymbals: a crowd of inharmonic plate modes (higher ones die sooner) plus stick noise and wash.
const cymbals={
  crash:      {n:320,low:700, high:16000,peak:8500,width:1.4,tau:.48, length:2.8, wash:1.5,band:[4500,15000],wtau:.22,stick:.7,body:.5, air:.55},
  china:      {n:260,low:700, high:14000,peak:7000,width:1.4,tau:.34, length:1.6, wash:1.7,band:[3500,13000],wtau:.15,stick:.8,body:.55, air:.55},
  splash:     {n:210,low:1100,high:16000,peak:9000,width:1.2,tau:.22, length:1.0, wash:1.2,band:[5000,15000],wtau:.09,stick:.6,body:.55, air:.5},
  ride:       {n:240,low:900, high:15000,peak:7500,width:1.4,tau:.55, length:2.0, wash:.3, band:[5000,14000],wtau:.25,stick:1.8,body:.24,air:.12},
  ride_bell:  {n:90, low:1400,high:13000,peak:5500,width:1.4,tau:.30, length:1.15, wash:.2, band:[5000,13000],wtau:.12,stick:2.4,body:.2,air:.06}
};
const EDGES=[2500,6000,10000];

// Partials and wash of one variant, split into four bands so each strength is just a new mix.
function plate(name,variant,rate){
  const c=cymbals[name],shape=random(seedOf(name,0)),rng=random(seedOf(name,variant+1));
  const length=Math.ceil(c.length*rate),bands=[0,1,2,3].map(()=>new Float32Array(length));
  const span=Math.log(c.high/c.low);
  for(let i=0;i<c.n;i++){
    const base=c.low*Math.exp(span*Math.pow((i+shape())/c.n,.9));
    const freq=base*(1+(rng()-.5)*.012);
    const octaves=Math.log2(freq/c.peak);
    const amp=(.25+.75*shape())*Math.exp(-.5*(octaves/c.width)**2)*(.75+.5*rng());
    const tau=Math.min(c.tau*1.5,c.tau*Math.pow(freq/6000,-1))*(.7+.6*shape());
    let band=0;while(freq>EDGES[band])band++;
    partial(bands[band],rate,freq,amp,tau,rng()*2*Math.PI);
  }
  const rms=bands.reduce((sum,b)=>{let e=0;const n=Math.min(length,Math.ceil(.03*rate));for(let i=0;i<n;i++)e+=b[i]*b[i];return sum+e/n;},0);
  const scale=.3*c.body/Math.sqrt(rms);
  for(const b of bands)for(let i=0;i<length;i++)b[i]*=scale;
  const wash=new Float32Array(length),stick=new Float32Array(length),ring=new Float32Array(length);
  noiseInto(wash,rate,rng,c.band,c.wash*.9,c.wtau,0,name==='crash'||name==='china'?.0025:.0004);
  noiseInto(wash,rate,rng,c.band,c.wash*c.air,c.tau*.55);
  if(c.stick)noiseInto(stick,rate,rng,[3500,12000],c.stick,.0032);
  // The bloom at the front of a cymbal stands well above its long tail.
  const burst=new Float32Array(length);
  if(name==='crash'||name==='china'||name==='splash'||name==='ride_bell')
    noiseInto(burst,rate,rng,[3500,15000],name==='ride_bell'?.9:name==='crash'?3.2:2.6,name==='crash'?.07:name==='ride_bell'?.025:.045,0,.002);
  if(name==='ride'){
    // The stick "ping": a small cluster of clear partials over the wash.
    for(const [f,a,t] of [[2630,.14,.16],[3170,.14,.15],[4020,.17,.13],[5230,.18,.12],[6610,.18,.11],[8170,.16,.09],[640,.05,.25]])
      partial(stick,rate,f*(1+(rng()-.5)*.012),a,t,rng()*2*Math.PI);
  }
  if(name==='ride_bell'){
    // A bell is not a harmonic stack: uneven ratios, each split into a slowly beating pair.
    for(const [f,a,t] of [[905,.42,.32],[1367,.36,.28],[1938,.46,.25],[2618,.36,.2],[3414,.34,.16],[4627,.3,.12],[6190,.22,.09]])
      for(const split of [1,1.0071])partial(f>2000?ring:stick,rate,f*split*(1+(rng()-.5)*.008),a*(split>1?.6:1),t,rng()*2*Math.PI);
  }
  return {bands,wash,stick,burst,ring};
}
function mixPlate({bands,wash,stick,burst,ring},layer){
  const gains=[[1.2,.75,.42,.25],[1,1,1,1],[.9,1.1,1.45,1.7]][layer];
  const hiss=[.45,1,1.45][layer],click=[.4,1,1.6][layer],bloom=[.35,1,1.5][layer],shine=[.2,1,2.1][layer];
  const out=new Float32Array(wash.length);
  for(let i=0;i<out.length;i++)
    out[i]=bands[0][i]*gains[0]+bands[1][i]*gains[1]+bands[2][i]*gains[2]+bands[3][i]*gains[3]+wash[i]*hiss+stick[i]*click+burst[i]*bloom+ring[i]*shine;
  return out;
}

// Loudness of ghost, normal and accent relative to each other.
const STEP=[.42,.66,1];
function finish(out){
  // Remove the last few ms of residue so a buffer never ends on a step.
  const fade=Math.min(out.length,Math.round(out.length*.12));
  for(let i=0;i<fade;i++)out[out.length-1-i]*=i/fade;
  return out;
}
const energy=out=>{let e=0;for(let i=0;i<out.length;i++)e+=out[i]*out[i];return e;};
const peak=out=>{let p=0;for(let i=0;i<out.length;i++)p=Math.max(p,Math.abs(out[i]));return p;};
const scale=(out,k)=>{for(let i=0;i<out.length;i++)out[i]*=k;};
// Level by energy, not by peak (a brighter hit is spikier), then keep the tallest peak just below full scale.
function level(layers){
  for(const takes of layers)for(const out of takes)scale(out,1/Math.sqrt(energy(out)));
  const room=.97/Math.max(...layers.flatMap((takes,layer)=>takes.map(out=>peak(out)*STEP[layer])));
  layers.forEach((takes,layer)=>takes.forEach(out=>scale(out,STEP[layer]*room)));
  return layers;
}

// Every strength and alternate take of one instrument: bank[layer][variant].
export function renderBank(name,rate){
  const takes=[...Array(variants(name)).keys()];
  const each=voice=>[0,1,2].map(layer=>takes.map(v=>voice(layer,v)));
  let raw;
  if(cymbals[name]){
    const plates=takes.map(v=>plate(name,v,rate));
    raw=each((layer,v)=>mixPlate(plates[v],layer));
  }else if(name==='snare')raw=each((layer,v)=>snare(layer,v,rate));
  else if(hats[name])raw=each((layer,v)=>hat(name,layer,v,rate));
  else if(name==='side_stick')raw=each((layer,v)=>sideStick(layer,v,rate));
  else if(drums[name])raw=each((layer,v)=>drum(name,layer,v,rate));
  else throw new Error('unknown instrument '+name);
  return level(raw.map(set=>set.map(finish)));
}
