// What the PC app does its own way. The web edition's build puts web/edition.mjs in this file's place.
export const edition={
  keeps:true, // recordings and a practice log stay on the PC
  band:true, // the PC can pick the drums out of a band
  practiceHint:' 최근 녹음 5개는 이 PC에 보관해요.',
  sending:'녹음을 보내고 있어요'
};
export const request=(url,options)=>fetch(url,options);
export function attach(){}
