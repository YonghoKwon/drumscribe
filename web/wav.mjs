// The samples of a plain WAV file as one channel, exactly as the PC app reads them: browsers scale 16-bit
// samples a little differently. Null for anything else, which the browser then decodes.
export function readWav(buffer,rate){
  const view=new DataView(buffer),word=at=>at+4<=view.byteLength?String.fromCharCode(...new Uint8Array(buffer,at,4)):'';
  if(word(0)!=='RIFF'||word(8)!=='WAVE')return null;
  let format=null;
  for(let at=12;at+8<=view.byteLength;){
    const name=word(at),size=view.getUint32(at+4,true),body=at+8;
    if(name==='fmt '&&body+16<=view.byteLength){
      const kind=view.getUint16(body,true);
      format={kind:kind===0xFFFE&&size>=26?view.getUint16(body+24,true):kind,channels:view.getUint16(body+2,true),
        rate:view.getUint32(body+4,true),bits:view.getUint16(body+14,true)};
    }else if(name==='data'&&format){
      const {kind,channels,bits}=format,width=bits/8;
      const read=kind===1&&bits===16?p=>view.getInt16(p,true)/32768:
        kind===1&&bits===24?p=>((view.getUint8(p)|view.getInt16(p+1,true)<<8))/8388608:
        kind===3&&bits===32?p=>view.getFloat32(p,true):null;
      if(!read||format.rate!==rate||channels<1||channels>2)return null;
      const length=Math.floor(Math.min(size,view.byteLength-body)/(width*channels)),mono=new Float32Array(length);
      for(let i=0,p=body;i<length;i++,p+=width*channels)mono[i]=channels===1?read(p):(read(p)+read(p+width))/2;
      return length?mono:null;
    }
    at=body+size+size%2;
  }
  return null;
}
