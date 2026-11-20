// Replay one generated PCM through the selected checkout's live engines.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const m = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const frontend = pathToFileURL(path.resolve(process.argv[3], 'frontend') + path.sep);
const {OnsetDetector} = await import(new URL('live-engine.mjs', frontend));
const {FlowFollower} = await import(new URL('performance-engine.mjs', frontend));
const {BeatClock} = await import(new URL('timing-engine.mjs', frontend));
const baseline = process.argv[4] === 'base';
const display = baseline ? null : new (await import(new URL('display-tempo.mjs', frontend))).DisplayTempo(m.bpm,m.start);
const detector = new OnsetDetector(m.rate);
for (const t of m.clicks) detector.excludeClick(t);
const follower = new FlowFollower(m.events, m.bpm, {startTime:m.start});
const target = new BeatClock({bpm:m.bpm, startTime:m.start, subdivision:4});
const bytes = fs.readFileSync(m.pcm);
const pcm = new Float32Array(bytes.buffer, bytes.byteOffset, bytes.length/4);
const trace = [], observations = [];
let offset = 0;
for (let frame = 0; frame/50 < m.end; frame++) {
  const now = frame/50;
  while (offset+128 <= now*m.rate) {
    const block = pcm.subarray(offset,offset+128);
    offset += 128;
    for (const hit of detector.process(block)) {
      if (hit.time < m.start-.05) continue;
      target.hit(hit);
      follower.hit(hit, offset/m.rate);
      if (follower.lastTimingHit) {
        const bpm = 60/follower.clock.seconds;
        observations.push({time:hit.time, available:offset/m.rate, family:hit.family, bpm});
        display?.observe(hit.time,bpm,hit.family);
      }
    }
  }
  follower.advance(now);
  trace.push({time:now, bpm:display?.value ?? Number((60/follower.clock.seconds).toFixed(1))});
}
const segments = m.clocks.filter((bar,i) => !i || bar.bpm !== m.clocks[i-1].bpm).map((bar,i,all) => {
  const end = all[i+1]?.start ?? m.end;
  const samples = trace.filter(s => s.time >= bar.start && s.time < end);
  const error = s => Math.abs(s.bpm-bar.bpm);
  const steady = samples.filter(s => s.time >= bar.start+8*60/bar.bpm);
  const lastBad = samples.findLastIndex(s => error(s) > 1+1e-9);
  const first = samples[lastBad+1];
  return {bar:bar.bar, bpm:bar.bpm, samples:steady.length, max:Math.max(...steady.map(error)),
    beats:i && first ? (first.time-bar.start)*bar.bpm/60 : null};
});
fs.writeFileSync(process.argv[5], JSON.stringify({segments, target:target.hits, observations, trace}));
