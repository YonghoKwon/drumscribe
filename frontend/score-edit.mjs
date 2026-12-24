// Pure rules for the PDF review screen. No DOM here, so Node can test them.
export const KIT=[['kick','킥'],['snare','스네어'],['side_stick','림'],['closed_hat','하이햇'],['open_hat','오픈 하이햇'],['pedal_hat','페달 하이햇'],
  ['high_tom','스몰 탐'],['mid_tom','미들 탐'],['floor_tom','플로어 탐'],['crash','크래시'],['ride','라이드'],['ride_bell','라이드 벨'],['china','차이나'],['splash','스플래시']];
// The three played most come first, so a phone shows them without scrolling; the order never changes between bars.
export const ROWS=['closed_hat','snare','kick','crash','ride','open_hat','high_tom','mid_tom','floor_tom','china','splash','ride_bell','side_stick','pedal_hat'];
export const NAMES=Object.fromEntries(KIT);
export const METERS=['4/4','3/4','2/4','6/8','7/8','5/4','12/8'];
const METER_REASON='음길이 합이 박자표와 달라요';
const SCAN_REASON='스캔한 악보는 틀릴 수 있으니 확인해 주세요';

export function fraction(value){
  const [n,d=1]=String(value).split('/').map(Number);
  return n/d;
}
export function barTicks(bar){
  return bar.pickup_quarters?fraction(bar.pickup_quarters)*4:fraction(bar.time_signature)*16;
}

// Sixteenth columns of one bar, grouped the way that meter is counted.
export function columns(bar){
  const [beats,unit]=bar.time_signature.split('/').map(Number),count=Math.ceil(barTicks(bar)-1e-9);
  const step=16/unit;
  const group=unit===8&&beats%3===0&&beats>=6?6:unit===8?2:unit===16?(beats%3===0&&beats>3?3:4):step;
  return Array.from({length:count},(_,tick)=>{
    const beat=Math.floor(tick/step)+1,inside=tick%step;
    let label='',name='';
    if(unit===4){label=inside?['','e','&','a'][inside]:String(beat);name=`${beat}박${inside?` ${inside+1}번째 칸`:''}`;}
    else if(unit===8){label=inside?'':String(beat);name=`8분음표 ${beat}번째${inside?' 뒤':''}`;}
    else if(unit===2){label=inside===0?String(beat):inside===4?'&':'';name=`${beat}박 ${inside+1}번째 칸`;}
    else{label=String(tick+1);name=`16분음표 ${tick+1}번째`;}
    return {tick,label,name,start:tick%group===0,shade:Math.floor(tick/group)%2===1,strong:inside===0};
  });
}

export function signatureRange(bars,index,scope){
  if(scope==='all')return [0,bars.length-1];
  let end=index;
  if(scope==='until_change')while(end+1<bars.length&&bars[end+1].time_signature===bars[index].time_signature)end++;
  return [index,end];
}
export const rangeText=([first,last])=>first===last?`${first+1}마디만`:`${first+1}~${last+1}마디`;

export function localReviews(score,bar){
  return bar.review.filter(r=>!(bar.scan_geometry&&r.reason===SCAN_REASON)&&(!r.question||!score.questions?.some(q=>q.id===r.question)));
}
export const reviewIndexes=score=>score.bars.flatMap((bar,i)=>localReviews(score,bar).length?[i]:[]);
// Meter, tempo and note length reasons change what is played, so those bars are always looked at one by one.
// The server checks the same words (service.ALONE).
export const ALONE=/박자|박과|시작 박|빠르기|BPM|길이|음가|시점/;
export function onlyReason(score,bar){
  const list=new Set(localReviews(score,bar).map(r=>r.reason)),[reason]=list;
  return list.size===1&&!ALONE.test(reason)?reason:null;
}
export const sameReason=(score,reason)=>score.bars.flatMap((bar,i)=>reason&&onlyReason(score,bar)===reason?[i]:[]);
export function numbersText(indexes){
  const runs=[];
  for(const i of indexes){const last=runs.at(-1);if(last&&last[1]===i-1)last[1]=i;else runs.push([i,i]);}
  return runs.map(([a,b])=>a===b?`${a+1}`:b===a+1?`${a+1}, ${b+1}`:`${a+1}~${b+1}`).join(', ')+'마디';
}
export function nextReview(indexes,from){
  return indexes.find(i=>i>from)??indexes.find(i=>i!==from)??null;
}

export function cleanHit(hit){
  const result={instrument:hit.instrument,tick:hit.tick};
  for(const key of ['flam','ghost','accent','duration_quarters','tremolo_slashes'])if(hit[key])result[key]=hit[key];
  return result;
}
const signature=hits=>hits.map(h=>JSON.stringify(h,Object.keys(h).sort())).sort().join('\n');
export const sameHits=(a,b)=>signature(a)===signature(b);
// Turning a cell back on brings its ghost, accent and flam back with it.
export function toggleHit(draft,saved,instrument,tick){
  const here=h=>h.instrument===instrument&&h.tick===tick;
  if(draft.some(here))return draft.filter(h=>!here(h));
  const before=saved.filter(here);
  return [...draft,...(before.length?before:[{instrument,tick}])];
}
export function usedInstruments(score,draft=[]){
  const used=new Set([...score.bars.flatMap(b=>b.hits),...draft].map(h=>h.instrument));
  return ROWS.filter(name=>used.has(name));
}
export function changes(saved,draft){
  const list=[],count=(hits,h)=>hits.filter(x=>x.instrument===h.instrument&&x.tick===h.tick).length;
  for(const h of draft)if(!count(saved,h))list.push({...h,added:true});
  for(const h of saved)if(!count(draft,h))list.push({...h,added:false});
  return list;
}
export function changeText(change,bar){
  const at=columns(bar)[Math.floor(change.tick)]?.name??'마디 뒤쪽';
  return `${NAMES[change.instrument]} ${at} ${change.added?'넣음':'뺌'}`;
}
// Put the same change into a bar somebody else has saved in the meantime.
export function reapply(list,hits){
  let result=[...hits];
  for(const {added,...hit} of list){
    const here=h=>h.instrument===hit.instrument&&h.tick===hit.tick;
    if(!added)result=result.filter(h=>!here(h));
    else if(!result.some(here))result.push(hit);
  }
  return result;
}
export function findBar(bars,old,index){
  const key=b=>JSON.stringify([b.source_measure,b.page,b.source_rect]);
  const same=bars.flatMap((b,i)=>key(b)===key(old)?[i]:[]);
  return same.sort((a,b)=>Math.abs(a-index)-Math.abs(b-index))[0]??null;
}

export function overflowText(rows){
  const bars=new Map();
  for(const r of rows)bars.set(r.measure,[...(bars.get(r.measure)??[]),`${NAMES[r.instrument]} ${r.count}개`]);
  return [...bars].map(([measure,parts])=>`${measure}마디: ${parts.join(', ')}`);
}

function lengthText(quarters,unit){
  const value=unit===8?quarters*2:quarters,text=Number(value.toFixed(2));
  return unit===8?`8분음표 ${text}개`:`${text}박`;
}
const PLAIN={
  '용도가 확정되지 않은 경로가 있어요':'무엇인지 알 수 없는 선이 있어요. 빠진 음이 없는지 봐 주세요.',
  '읽지 못한 윤곽 도형을 확인해 주세요':'읽지 못한 기호가 있어요. 빠진 음이 없는지 봐 주세요.',
  '대조되지 않은 사진 기호':'확실히 읽지 못한 기호가 있어요. 원본과 비교해 주세요.',
  '사진 기호 모양을 확인해 주세요':'확실히 읽지 못한 기호가 있어요. 원본과 비교해 주세요.',
  '두 성부의 길이가 달라요':'위쪽 음표와 아래쪽 음표의 길이가 서로 달라요. 빠진 음이 없는지 봐 주세요.',
  '두 성부의 음표 열과 타격 시점이 달라요':'위쪽과 아래쪽 음이 함께 치는 자리인지 봐 주세요.',
  '같은 열의 두 성부에서 시작 박이 달라요':'위쪽과 아래쪽 음이 함께 치는 자리인지 봐 주세요.',
  '음표·쉼표·괄호의 사용 횟수를 확인해 주세요':'음이나 쉼표 하나를 빠뜨렸거나 두 번 읽었을 수 있어요.',
  '사용 횟수가 하나가 아닌 음표 머리를 확인해 주세요':'음 하나를 빠뜨렸거나 두 번 읽었을 수 있어요.',
  '괄호 한 쌍을 확인해 주세요':'괄호가 한쪽만 보여요. 작게 치는 음(고스트)인지 봐 주세요.',
  '작은 음표 머리의 괄호 여부를 확인해 주세요':'작은 음표가 있어요. 작게 치는 음(고스트)인지 봐 주세요.',
  '같은 패턴의 다른 마디에 있는 괄호가 이 음표에도 필요한지 확인해 주세요':'비슷한 마디에는 고스트 괄호가 있어요. 이 마디에도 있는지 봐 주세요.',
  '기호와 음표의 연결을 확인해 주세요':'어느 음의 기호인지 확실하지 않아요. 원본과 비교해 주세요.',
  '연결할 음표가 없는 아티큘레이션':'악센트 같은 표시가 어느 음의 것인지 알 수 없어요.',
  '표지에 가까운 머리가 여럿이에요':'표시가 어느 음의 것인지 확실하지 않아요.',
  '연결할 본음이 없는 꾸밈음':'꾸밈음이 어느 음에 붙는지 알 수 없어요.',
  '짧은 기둥의 꾸밈음 연결을 확인해 주세요':'꾸밈음이 어느 음에 붙는지 봐 주세요.',
  '같은 앞뒤 마디와 리듬에서 머리 하나의 차이를 확인해 주세요':'비슷한 앞뒤 마디와 음 하나가 달라요. 원본도 그런지 봐 주세요.',
  '가까운 마디의 같은 리듬과 음표 머리 하나가 달라요':'비슷한 앞뒤 마디와 음 하나가 달라요. 원본도 그런지 봐 주세요.',
  '박자표와 성부 길이를 대조해 주세요':'음 길이가 박자와 맞지 않아요. 빠진 음이나 쉼표가 없는지 봐 주세요.',
  '오선의 획 경계가 흐려 박과 기호를 대조해 주세요':'그림이 흐려서 잘못 읽었을 수 있어요. 원본과 비교해 주세요.',
  '빠르기를 읽지 못했어요. BPM을 확인해 주세요':'빠르기를 읽지 못해서 120으로 두었어요. 원본의 BPM을 넣어 주세요.'
};
export function explain(bar,review){
  if(review.reason!==METER_REASON)return PLAIN[review.reason]??review.reason;
  const unit=Number(bar.time_signature.split('/')[1]);
  if(review.actual==null)return `음 길이가 박자표 ${bar.time_signature}와 맞지 않아요. 박자가 바뀌는 마디인지 봐 주세요.`;
  const actual=fraction(review.actual),expected=barTicks(bar)/4;
  return `${bar.time_signature}(${lengthText(expected,unit)})로 읽었는데 음은 ${lengthText(actual,unit)}${actual<expected?'뿐':''}이에요. 박자가 바뀌는 마디인지 봐 주세요.`;
}
export function reasons(score,bar){
  return [...new Set(localReviews(score,bar).map(r=>explain(bar,r)))];
}
// Which tool fixes this bar: the meter, the tempo, or the grid.
export function remedy(score,bar){
  const list=localReviews(score,bar).map(r=>r.reason);
  return list.some(r=>/BPM/.test(r))?'tempo':list.some(r=>r===METER_REASON||/박자표/.test(r))?'meter':null;
}
export function meterHint(bar){
  const review=bar.review.find(r=>r.reason===METER_REASON&&r.actual!=null);
  if(!review)return null;
  const quarters=fraction(review.actual);
  return METERS.find(m=>fraction(m)*4===quarters)??null;
}
export function markPoints(score,bar){
  const [x0,y0,x1,y1]=bar.source_rect??[0,0,0,0];
  return localReviews(score,bar).map(r=>r.xy??(r.x!=null&&r.y!=null?[r.x,r.y]:null))
    .filter(p=>p&&p[0]>=x0&&p[0]<=x1&&p[1]>=y0&&p[1]<=y1);
}
