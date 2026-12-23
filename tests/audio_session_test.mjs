import assert from 'node:assert/strict';
import {forCapture,forPlayback} from '../frontend/audio-session.mjs';

const use=value=>Object.defineProperty(globalThis,'navigator',{value,configurable:true});
// No navigator, no API: nothing happens.
for(const value of [undefined,{}]){use(value);forCapture();forPlayback();}
const audioSession={type:'auto'};use({audioSession});
forCapture();assert.equal(audioSession.type,'play-and-record');
forPlayback();assert.equal(audioSession.type,'playback');
// A browser that refuses the value must not break the screen.
use({audioSession:{set type(value){throw new Error(value);}}});forCapture();forPlayback();
console.log('audio session: PASS');
