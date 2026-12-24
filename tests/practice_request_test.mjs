import assert from 'node:assert/strict';
import {File} from 'node:buffer';
import {newPracticeId,pollPractice,receivePractice,rememberPractice,recentPractices} from '../frontend/practice-request.mjs';

const status=(body,code=200)=>new Response(JSON.stringify(body),{status:code});
const job='b'.repeat(32), id='a'.repeat(32);

// Advance the polling clock to exercise the full disconnected interval.
let now=0, polls=0, updates=[];
globalThis.fetch=async()=>{
  polls++;
  if(now>=310000)return status({status:'done'});
  if(polls%2)throw new TypeError('offline');
  return new Response('gateway',{status:[502,503,504][polls%3]});
};
const result=await pollPractice('/status',{
  update:row=>updates.push(row),now:()=>now,wait:ms=>{now+=ms;}
});
assert.equal(result.status,'done');
assert(now>=310000&&now<320000);
assert(updates.every(row=>row.message==='다시 연결하고 있어요'));
assert.equal(updates.at(-1).manual,true);
assert.equal(updates.filter(row=>row.manual).length,1);

// A missing response may be followed by a successful lookup of the same POST.
const take={job,id,file:new File(['fixture'],'fixture.wav'),options:{start_bar:2},metadata:{mode:'file'}};
let calls=[];
globalThis.fetch=async(url,options)=>{
  calls.push([url,options.method,options.body?.get('request_id')]);
  if(options.method==='POST')throw new TypeError('response lost');
  return status({status:'queued'});
};
assert.equal((await receivePractice(take)).id,id);
assert.deepEqual(calls.map(c=>c[1]),['POST',undefined]);
assert.equal((await receivePractice(take)).id,id);
assert.equal(calls.filter(c=>c[1]==='POST').length,1);

// If the existing ID is explicitly marked as a failed upload, retry with a new ID.
globalThis.fetch=async(url,options)=>{
  if(options.method==='POST'){
    const replacement=options.body.get('request_id');
    assert.match(replacement,/^[a-f0-9]{32}$/);
    assert.notEqual(replacement,id);
    return status({id:replacement},202);
  }
  return status({status:'failed',stage:'uploading'});
};
assert.notEqual((await receivePractice(take)).id,id);

const entries=new Map();
globalThis.localStorage={getItem:key=>entries.get(key),setItem:(key,value)=>entries.set(key,value)};
const rows=Array.from({length:4},()=>({job,id:newPracticeId(),status:'pending'}));
for(const row of rows)rememberPractice(row);
rememberPractice({...rows[1],status:'done'},false);
assert.deepEqual(recentPractices().map(row=>row.id),rows.slice(1).reverse().map(row=>row.id));
assert.equal(recentPractices().at(-1).status,'done');
console.log('Practice upload, reconnection and recent results passed');
