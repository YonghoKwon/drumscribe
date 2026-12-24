// Pure rules of the PDF review screen: grid columns, scopes, reasons, and edits kept across a conflict.
import assert from 'node:assert/strict';
import {barTicks,changes,changeText,cleanHit,columns,explain,findBar,meterHint,nextReview,numbersText,onlyReason,sameReason,overflowText,rangeText,
  reapply,reasons,remedy,reviewIndexes,sameHits,signatureRange,toggleHit,usedInstruments} from '../frontend/score-edit.mjs';

const bar=(meter,extra={})=>({time_signature:meter,hits:[],review:[],...extra});
for(const [meter,count,starts] of [['4/4',16,[0,4,8,12]],['3/4',12,[0,4,8]],['2/4',8,[0,4]],['6/8',12,[0,6]],['12/8',24,[0,6,12,18]],['7/8',14,[0,2,4,6,8,10,12]],['5/4',20,[0,4,8,12,16]]]){
  const cells=columns(bar(meter));
  assert.equal(cells.length,count,meter);assert.deepEqual(cells.filter(c=>c.start).map(c=>c.tick),starts,meter);
  assert.ok(cells.every(c=>c.name),meter);
}
assert.equal(columns(bar('4/4',{pickup_quarters:'1'})).length,4);assert.equal(barTicks(bar('6/8')),12);

const bars=['4/4','2/4','4/4','4/4','3/4'].map(m=>bar(m));
assert.deepEqual(signatureRange(bars,1,'measure'),[1,1]);assert.deepEqual(signatureRange(bars,2,'until_change'),[2,3]);assert.deepEqual(signatureRange(bars,3,'all'),[0,4]);
assert.equal(rangeText([1,1]),'2마디만');assert.equal(rangeText([2,3]),'3~4마디');
assert.equal(nextReview([2,5],2),5);assert.equal(nextReview([2,5],5),2);assert.equal(nextReview([5],5),null);

const wrong='음길이 합이 박자표와 달라요',two=bar('4/4',{review:[{reason:wrong,actual:'2'}]}),four=bar('2/4',{review:[{reason:wrong,actual:'4'}]});
assert.equal(meterHint(two),'2/4');assert.equal(meterHint(four),'4/4');assert.equal(meterHint(bar('4/4')),null);
assert.match(explain(two,two.review[0]),/4박\)로 읽었는데 음은 2박뿐/);
const score={bars:[bar('4/4'),two,four],questions:[]};
assert.equal(remedy(score,two),'meter');assert.equal(remedy(score,bar('4/4')),null);assert.deepEqual(reviewIndexes(score),[1,2]);assert.equal(reasons(score,two).length,1);

// Off and on again brings the drawn details back, so nothing counts as changed.
const saved=[{instrument:'snare',tick:4,ghost:true,flam:true},{instrument:'kick',tick:0}];
const off=toggleHit(saved,saved,'snare',4),on=toggleHit(off,saved,'snare',4);
assert.ok(!sameHits(off,saved));assert.ok(sameHits(on,saved));
assert.deepEqual(cleanHit({instrument:'kick',tick:0,ghost:false,xy:[1,2]}),{instrument:'kick',tick:0});
const mine=changes(saved,toggleHit(off,saved,'kick',8));
assert.deepEqual(mine.map(c=>changeText(c,bar('4/4'))),['킥 3박 넣음','스네어 2박 뺌']);
assert.deepEqual(reapply(mine,[...saved,{instrument:'ride',tick:2}]).map(h=>h.instrument+h.tick),['kick0','ride2','kick8']);
assert.deepEqual(usedInstruments({bars:[{hits:saved}]},[{instrument:'crash',tick:0}]),['snare','kick','crash']);

// A bar inserted in front moves ours; a bar that is gone is not found.
const placed=n=>bar('4/4',{source_measure:n,page:0,source_rect:[n,0,n+1,1]}),old=placed(3);
assert.equal(findBar([placed(1),placed(1),placed(2),placed(3)],old,2),3);assert.equal(findBar([placed(1)],old,0),null);
assert.deepEqual(overflowText([{measure:3,instrument:'kick',count:1},{measure:3,instrument:'snare',count:2}]),['3마디: 킥 1개, 스네어 2개']);
// Only bars with that one reason are offered together; meter reasons never are.
const shape={reason:'읽지 못한 윤곽 도형을 확인해 주세요'},marked=(...review)=>bar('4/4',{review});
const many={questions:[{id:'q'}],bars:[marked(shape),marked(shape,shape),marked(shape,{reason:'괄호 한 쌍을 확인해 주세요'}),marked({reason:wrong}),marked(shape,{reason:'질문',question:'q'}),marked(),marked(shape)]};
assert.deepEqual(sameReason(many,shape.reason),[0,1,4,6]);assert.equal(onlyReason(many,many.bars[3]),null);assert.deepEqual(sameReason(many,null),[]);
assert.equal(numbersText([0,1,2,4,6,7]),'1~3, 5, 7, 8마디');
const all=usedInstruments({bars:[{hits:['pedal_hat','kick','crash','snare','ride','closed_hat'].map(instrument=>({instrument,tick:0}))}]});
assert.deepEqual(all.slice(0,3),['closed_hat','snare','kick']);
console.log('PASS score edit rules');
