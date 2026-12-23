// Spectrum and envelope measures for the ROUND-K1 sound gates.
export function spectrum(samples){
  let n=1;while(n<samples.length*2)n*=2;
  const re=new Float64Array(n),im=new Float64Array(n);re.set(samples);
  for(let i=1,j=0;i<n;i++){
    let bit=n>>1;for(;j&bit;bit>>=1)j^=bit;j|=bit;
    if(i<j){const a=re[i];re[i]=re[j];re[j]=a;}
  }
  for(let len=2;len<=n;len*=2){
    const step=-2*Math.PI/len;
    for(let k=0;k<len/2;k++){
      const c=Math.cos(step*k),s=Math.sin(step*k);
      for(let i=k;i<n;i+=len){
        const j=i+len/2,x=re[j]*c-im[j]*s,y=re[j]*s+im[j]*c;
        re[j]=re[i]-x;im[j]=im[i]-y;re[i]+=x;im[i]+=y;
      }
    }
  }
  const power=new Float64Array(n/2);
  for(let i=0;i<n/2;i++)power[i]=re[i]*re[i]+im[i]*im[i];
  return {power,hz:i=>i/n,n};
}
export function analyze(samples,rate){
  const {power,n}=spectrum(samples);
  const hz=i=>i*rate/n;
  let total=0,weighted=0;
  for(let i=1;i<power.length;i++){total+=power[i];weighted+=power[i]*hz(i);}
  // Strongest single component: the best 3 Hz wide slice of the spectrum.
  const half=Math.max(1,Math.round(1.5*n/rate));
  let sum=0,best=0;
  for(let i=0;i<power.length;i++){sum+=power[i];if(i>2*half)sum-=power[i-2*half-1];best=Math.max(best,sum);}
  // Fundamental: the strongest peak below 400 Hz (drums).
  let fund=0,peakPower=0;
  for(let i=Math.ceil(30*n/rate);hz(i)<400;i++)if(power[i]>peakPower){peakPower=power[i];fund=hz(i);}
  let peak=0,energy=0;
  for(let i=0;i<samples.length;i++){peak=Math.max(peak,Math.abs(samples[i]));energy+=samples[i]**2;}
  let a25=0;while(Math.abs(samples[a25])<peak*.25)a25++;
  // Last 20 ms window within 40 dB of the loudest one.
  const win=Math.round(.02*rate),levels=[];
  for(let i=0;i<samples.length;i+=win){
    let e=0;for(let j=i;j<Math.min(i+win,samples.length);j++)e+=samples[j]**2;
    levels.push(Math.sqrt(e/win));
  }
  const top=Math.max(...levels),last=levels.findLastIndex(v=>v>top*.01);
  // Loudness: RMS over the first 400 ms.
  let early=0;const span=Math.round(.4*rate);
  for(let i=0;i<Math.min(span,samples.length);i++)early+=samples[i]**2;
  return {centroid:weighted/total,top:best/total,fund,peak,a25:a25/rate,t40:(last+1)*win/rate,loud:10*Math.log10(early/span),energy};
}
