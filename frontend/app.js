'use strict';
const $ = id => document.getElementById(id);
let selectedFile, recorder, chunks = [], stream, currentJob, renderer, recTimer;
let scoreLoaded = false, scoreResizeTimer;
let ghostCells = new Set();

const MAX_BYTES = 128 * 1024 * 1024;
// Server stage -> step shown in the progress list.
const STEP_OF = {uploading: 'read', queued: 'read', decoding: 'read', separating: 'separate', transcribing: 'transcribe', tracking_beats: 'beats', notating: 'notate', done: 'notate'};
const STAGE_TEXT = {uploading: '파일을 올리고 있습니다', queued: '앞선 분석이 끝나기를 기다리고 있습니다', decoding: '음원을 읽고 있습니다', separating: '밴드 음원에서 드럼 소리를 분리하고 있습니다', transcribing: '어떤 북과 심벌을 쳤는지 찾고 있습니다', tracking_beats: '박자를 찾고 있습니다', notating: '악보를 그리고 있습니다', done: '악보가 준비되었습니다'};
const MODE_HINT = {band: '드럼 소리를 골라 채보합니다.', drums: '드럼 소리만 들어 있는 녹음에 맞습니다.'};

// Explicit band also keeps the safe default on an older running backend.
const mode = () => document.querySelector('input[name="mode"]:checked') ? 'drums' : 'band';
function setView(view) { document.body.dataset.view = view; document.querySelector('main').scrollTop = 0; window.scrollTo(0, 0); }
const audioSession = import('/audio-session.mjs');
function showError(message) { $('error').textContent = message; $('error').hidden = false; }
function clearError() { $('error').hidden = true; }
function busy(value) {
  for (const id of ['audioFile', 'record']) $(id).disabled = value;
  for (const input of document.querySelectorAll('input[name="mode"]')) input.disabled = value;
  $('submit').disabled = value || !selectedFile;
}
function formatSize(bytes) { return bytes < 1048576 ? `${Math.max(1, Math.round(bytes / 1024))}KB` : `${(bytes / 1048576).toFixed(1)}MB`; }
const UPLOAD_LIMIT_BYTES = 128 * 1048576, UPLOAD_LIMIT_SECONDS = 600;
function limitWarning(title, text) {
  const dialog = $('limitDialog');
  $('limitTitle').textContent = title; $('limitText').textContent = text;
  if (dialog.showModal) dialog.showModal(); else alert(`${title}
${text}`);
}
function mediaSeconds(file) {
  return new Promise(resolve => {
    const media = document.createElement(file.type.startsWith('video') ? 'video' : 'audio');
    const url = URL.createObjectURL(file);
    const done = value => { URL.revokeObjectURL(url); resolve(value); };
    media.preload = 'metadata';
    media.onloadedmetadata = () => done(Number.isFinite(media.duration) ? media.duration : null);
    media.onerror = () => done(null);
    setTimeout(() => done(null), 8000);
    media.src = url;
  });
}
async function checkLimits(file) {
  if (file.size > UPLOAD_LIMIT_BYTES) {
    limitWarning('파일이 128MB를 넘어요', `고른 파일은 ${formatSize(file.size)}예요. 128MB까지 올릴 수 있어요. 아이폰으로 찍은 영상은 1분에 100~350MB라 금방 넘어요. 소리만 담긴 파일(M4A 등)로 바꾸거나 짧게 잘라서 올려 주세요.`);
    return false;
  }
  const seconds = await mediaSeconds(file);
  if (seconds && seconds > UPLOAD_LIMIT_SECONDS) {
    const minutes = Math.floor(seconds / 60), rest = Math.round(seconds % 60);
    limitWarning('10분이 넘는 파일이에요', `고른 파일은 ${minutes}분 ${rest}초예요. 한 번에 10분까지 분석할 수 있어요. 필요한 부분만 10분 이하로 잘라서 올려 주세요.`);
    return false;
  }
  return true;
}
function chooseFile(file, label) {
  if (file && !label) {
    checkLimits(file).then(ok => { if (!ok && selectedFile === file) { chooseFile(null); $('audioFile').value = ''; } });
  }
  selectedFile = file;
  $('drop').classList.toggle('has-file', !!file);
  $('fileName').textContent = file ? `${label || file.name} (${formatSize(file.size)})` : '영상(MP4)이나 음원(WAV, MP3, M4A)을 여기에 끌어다 놓아도 됩니다 · 최대 10분, 128MB';
  $('currentFile').textContent = file ? (label || file.name) : '';
  $('sheetTitle').textContent = file ? (label || file.name).replace(/\.[a-z0-9]{2,4}$/i, '') : '';
  $('submit').disabled = !file;
}
async function jsonRequest(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
  return data;
}

// One bar of a basic rock beat, drawn the way the result will look.
function drawGroove() {
  const parts = [];
  for (let y = 24; y <= 64; y += 10) parts.push(`<path d="M0 ${y}H330" stroke="currentColor" stroke-width="1" opacity=".35"/>`);
  parts.push('<path d="M.5 24V64M329.5 24V64" stroke="currentColor" stroke-width="1" opacity=".35"/>');
  for (let i = 0; i < 8; i++) {
    const x = 30 + i * 38;
    parts.push(`<path d="M${x - 5} 9l10 10M${x + 5} 9l-10 10" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>`);
    let low = 14;
    if (i % 4 === 0) { low = 59; parts.push(`<ellipse cx="${x}" cy="59" rx="6.2" ry="4.6" transform="rotate(-20 ${x} 59)" fill="currentColor"/>`); }
    if (i % 4 === 2) { low = 39; parts.push(`<ellipse cx="${x}" cy="39" rx="6.2" ry="4.6" transform="rotate(-20 ${x} 39)" fill="currentColor"/>`); }
    parts.push(`<path d="M${x + 5.6} ${low}V-14" stroke="currentColor" stroke-width="1.6"/>`);
  }
  for (const start of [0, 4]) parts.push(`<path d="M${30 + start * 38 + 4.8} -12H${30 + (start + 3) * 38 + 6.4}" stroke="currentColor" stroke-width="5"/>`);
  $('groove').setAttribute('viewBox', '0 -16 330 84');
  $('groove').innerHTML = parts.join('');
}
drawGroove();

// Reading guide printed on the sheet: where each drum sits on the staff.
function drawLegend() {
  const items = [['킥', 45, 'dot'], ['스네어', 25, 'dot'], ['플로어 탐', 35, 'dot'], ['미들 탐', 20, 'dot'], ['스몰 탐', 15, 'dot'], ['하이햇', 5, 'x'], ['오픈 하이햇', 5, 'open'], ['페달 하이햇', 55, 'x'], ['라이드', 10, 'x'], ['크래시', 0, 'x']];
  const parts = [];
  for (let y = 10; y <= 50; y += 10) parts.push(`<path d="M0 ${y}H676" stroke="currentColor" stroke-width="1" opacity=".3"/>`);
  items.forEach(([name, y, kind], i) => {
    const x = 34 + i * 67.5;
    if (y === 0) parts.push(`<path d="M${x - 10} 0H${x + 10}" stroke="currentColor" stroke-width="1" opacity=".5"/>`);
    if (kind === 'dot') parts.push(`<ellipse cx="${x}" cy="${y}" rx="6" ry="4.4" transform="rotate(-20 ${x} ${y})" fill="currentColor"/>`);
    else parts.push(`<path d="M${x - 4.5} ${y - 4.5}l9 9M${x + 4.5} ${y - 4.5}l-9 9" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>`);
    if (kind === 'open') parts.push(`<circle cx="${x}" cy="${y - 13}" r="3.4" fill="none" stroke="currentColor" stroke-width="1.3"/>`);
    parts.push(`<text x="${x}" y="78" text-anchor="middle" font-size="11.5" fill="currentColor">${name}</text>`);
  });
  $('legend').setAttribute('viewBox', '0 -20 676 104');
  $('legend').innerHTML = parts.join('');
}
drawLegend();
$('legendToggle').addEventListener('click', () => {
  const expanded = $('legendToggle').getAttribute('aria-expanded') === 'false';
  $('legendToggle').setAttribute('aria-expanded', String(expanded));
  $('legendToggle').textContent = expanded ? '악기 위치 접기' : '악기 위치 보기';
});

for (const input of document.querySelectorAll('input[name="mode"]')) input.addEventListener('change', () => { $('modeHint').textContent = MODE_HINT[mode()]; });
$('audioFile').addEventListener('change', () => { clearError(); chooseFile($('audioFile').files[0]); });

const drop = $('drop');
drop.addEventListener('drop', event => { const file = event.dataTransfer?.files?.[0]; if (file && !$('audioFile').disabled) { clearError(); chooseFile(file); } });

function recordingUi(on) {
  $('recording').hidden = !on; $('pickRow').hidden = on; $('stop').disabled = !on;
  clearInterval(recTimer);
  if (on) {
    const started = Date.now();
    const tick = () => { const s = Math.floor((Date.now() - started) / 1000); $('recTime').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
    tick(); recTimer = setInterval(tick, 500);
  }
}
$('record').addEventListener('click', async () => {
  clearError();
  try {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('지금 주소로는 녹음할 수 없습니다. https 주소로 접속하거나, 녹음한 파일을 올려 주세요.');
    (await audioSession).forCapture();
    stream = await navigator.mediaDevices.getUserMedia({audio: true});
    const mime = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', 'audio/ogg'].find(x => MediaRecorder.isTypeSupported(x));
    recorder = new MediaRecorder(stream, mime ? {mimeType: mime} : undefined); chunks = [];
    recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
    recorder.onstop = () => {
      const type = recorder.mimeType || mime || 'audio/webm';
      const extension = type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : 'webm';
      stream.getTracks().forEach(x => x.stop()); audioSession.then(session => session.forPlayback());
      recordingUi(false); busy(false);
      chooseFile(new File(chunks, `recording.${extension}`, {type}), '방금 녹음한 연주');
    };
    recorder.start(); busy(true); recordingUi(true);
  } catch (error) {
    stream?.getTracks().forEach(x => x.stop()); recordingUi(false); busy(false);
    audioSession.then(session => session.forPlayback());
    showError(error.name === 'NotAllowedError' ? '마이크 사용이 허용되지 않았습니다. 브라우저 설정에서 마이크를 허용해 주세요.' : error.message);
  }
});
$('stop').addEventListener('click', () => { if (recorder?.state === 'recording') recorder.stop(); });

function showSteps(stage) {
  const order = ['read', 'separate', 'transcribe', 'beats', 'notate'];
  const now = order.indexOf(STEP_OF[stage] || 'read');
  for (const item of $('steps').children) {
    const index = order.indexOf(item.dataset.step);
    item.hidden = item.dataset.step === 'separate' && mode() === 'drums';
    item.classList.toggle('done', index < now || stage === 'done');
    item.classList.toggle('now', index === now && stage !== 'done');
  }
}
async function draw(state) {
  const response = await fetch(`${state.result.musicxml}?v=${state.revision}`, {cache: 'no-store'});
  if (!response.ok) throw new Error('악보 파일을 불러오지 못했습니다. 다시 시도해 주세요.');
  if (!window.opensheetmusicdisplay) throw new Error('악보를 그리는 도구를 불러오지 못했습니다. 서버를 다시 실행해 주세요.');
  if (!renderer) renderer = new opensheetmusicdisplay.OpenSheetMusicDisplay($('score'), {autoResize: false, backend: 'svg', newSystemFromXML: true, drawTitle: false, drawSubtitle: false, drawComposer: false, drawLyricist: false, drawCredits: false, drawPartNames: false, drawMetronomeMarks: false, followCursor: false});
  // The sheet has its own reading guide, so drop the text legend embedded in the file (the download keeps it).
  const xml = new DOMParser().parseFromString(await response.text(), 'application/xml');
  for (const words of [...xml.querySelectorAll('direction words')]) words.closest('direction').remove();
  ghostCells = readGhostCells(xml);
  scoreLoaded = false;
  await renderer.load(xml); scoreLoaded = true; renderFourBarSystems();
  $('print').disabled = false;
  const notes = [`${state.measure_count}마디`, `${Number(state.bpm.toFixed(2))} BPM`];
  if (state.omitted_events) notes.push(`악보에 넣지 못한 타격 ${state.omitted_events}개`);
  if (state.mode === 'auto' && state.selected_mode) notes.push(state.selected_mode === 'band' ? '반주에서 드럼을 골랐습니다' : '드럼 녹음으로 분석했습니다');
  $('scoreInfo').textContent = notes.join(', ');
  await loadListening(state);
}
function scoreWidth() { return document.documentElement.clientWidth || innerWidth; }
function systemMeasureCounts() {
  return (renderer?.GraphicSheet?.MusicPages || []).flatMap(page => page.MusicSystems)
    .map(system => system.StaffLines[0].Measures.length);
}
function renderFourBarSystems() {
  if (!scoreLoaded) return;
  // Four bars per line on wide screens; a phone held upright gets two readable bars.
  const perLine = scoreWidth() < 560 ? 2 : 4;
  renderer.EngravingRules.RenderXMeasuresPerLineAkaSystem = perLine;
  renderer.EngravingRules.NewSystemAtXMLNewSystemAttribute = perLine === 4;
  // XML breaks alone allow an earlier break when the rhythmic cells are wide.
  for (const zoom of perLine === 4 ? [1, .9, .8, .75, .7, .65, .6, .55, .5] : [.8, .75, .7, .65, .6]) {
    renderer.Zoom = zoom; renderer.render();
    const counts = systemMeasureCounts();
    if (counts.length && counts.slice(0, -1).every(count => count === perLine) && counts.at(-1) <= perLine) break;
  }
  drawGhostParentheses(renderer, $('score'), ghostCells);
  mapScore();
}

// iOS fires resize when the address bar shows or hides while scrolling.
// Only a width change needs a new layout; re-rendering on height changes
// collapses the sheet for a moment and throws the page back to the top.
let lastLayoutWidth = scoreWidth();
window.addEventListener('resize', () => {
  if (Math.abs(scoreWidth() - lastLayoutWidth) < 2) return;
  lastLayoutWidth = scoreWidth();
  clearTimeout(scoreResizeTimer);
  scoreResizeTimer = setTimeout(renderFourBarSystems, 150);
});
function links(state) {
  $('midiLink').href = `/api/jobs/${state.id}/midi`;
  $('xmlLink').href = state.result.musicxml; $('jsonLink').href = state.result.events;
  for (const id of ['xmlLink', 'jsonLink', 'midiLink']) { $(id).hidden = false; $(id).setAttribute('download', ''); }
}
async function poll(id) {
  for (;;) {
    const state = await jsonRequest(`/api/jobs/${id}`);
    if (id !== currentJob) return;
    if (state.title && !selectedFile) {
      $('currentFile').textContent = state.title;
      $('sheetTitle').textContent = state.title.replace(/\.[a-z0-9]{2,4}$/i, '');
      document.querySelector('input[name=mode]').checked = state.mode === 'drums';
      $('modeHint').textContent = MODE_HINT[mode()];
    }
    $('status').textContent = STAGE_TEXT[state.stage] || state.stage; $('progress').value = state.progress; showSteps(state.stage);
    if (state.status === 'failed') throw new Error(state.error || '분석하지 못했습니다. 다른 파일로 다시 시도해 주세요.');
    if (state.status === 'done') {
      $('bpm').value = state.bpm.toFixed(2); $('firstBeat').value = state.first_beat.toFixed(3); $('firstBeat').max = state.duration;
      $('notationStart').value = (state.notation_start ?? state.notation_window?.start ?? 0).toFixed(3); $('notationStart').max = state.duration;
      for (const name of ['bpm', 'firstBeat', 'notationStart', 'rescore']) $(name).disabled = false;
      practiceScore = state; links(state); setView('result'); await draw(state); return;
    }
    await new Promise(resolve => setTimeout(resolve, 800));
  }
}
$('uploadForm').addEventListener('submit', async event => {
  event.preventDefault(); clearError();
  if (!selectedFile) return showError('먼저 파일을 선택하거나 녹음해 주세요.');
  if (selectedFile.size > MAX_BYTES) return showError('파일이 128MB를 넘습니다. 더 짧게 자르거나 MP3로 바꿔 올려 주세요.');
  busy(true);
  for (const id of ['bpm', 'firstBeat', 'notationStart', 'rescore', 'print']) $(id).disabled = true;
  for (const id of ['xmlLink', 'jsonLink', 'midiLink']) $(id).hidden = true;
  $('status').textContent = STAGE_TEXT.uploading; $('progress').value = 0; showSteps('uploading'); setView('working');
  try {
    const data = new FormData(); data.append('file', selectedFile); data.append('mode', mode());
    const job = await jsonRequest('/api/jobs', {method: 'POST', body: data});
    currentJob = job.id;
    history.replaceState({}, '', `?job=${encodeURIComponent(job.id)}`);
    resetPlayer(); resetPractice(); await poll(job.id);
  } catch (error) {
    if (document.body.dataset.view !== 'result') {
      history.replaceState({}, '', location.pathname);
      currentJob = undefined;
      setView('home');
    }
    showError(error.message);
  } finally { busy(false); }
});

for (const button of document.querySelectorAll('.stepper button')) button.addEventListener('click', () => {
  const input = $(button.dataset.target);
  if (input.disabled) return;
  const digits = button.dataset.target === 'bpm' ? 2 : 3;
  const next = Math.max(Number(input.min) || 0, Number(input.value) + Number(button.dataset.delta));
  input.value = (input.max ? Math.min(Number(input.max), next) : next).toFixed(digits);
});
$('gridForm').addEventListener('submit', async event => {
  event.preventDefault(); clearError(); if (!currentJob) return;
  $('rescore').disabled = true;
  try {
    const state = await jsonRequest(`/api/jobs/${currentJob}/notation`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({bpm: Number($('bpm').value), first_beat: Number($('firstBeat').value), notation_start: Number($('notationStart').value)})});
    resetPractice(); practiceScore = state; await draw(state); $('status').textContent = '박자 보정 완료';
  } catch (error) { showError(error.message); } finally { $('rescore').disabled = false; }
});
$('print').addEventListener('click', () => window.print());
$('restart').addEventListener('click', () => {
  history.replaceState({}, '', location.pathname); currentJob = undefined; clearError(); resetPlayer(); resetPractice(); $('audioFile').value = ''; chooseFile(undefined); setView('home');
});

// ---- Listening along: the recording plays while a playhead crosses the sheet,
// and the notes on the sheet can be heard on top of it. ----
const audio = $('audio');
const SPEEDS = [1, .75, .5];
let steps = [], timing = null, hits = [], hitIndex = 0, head;
let audioKind = null, pendingTime = null, source = 'original', overlay = true, rate = 1;
let audioCtx, master, tickTimer, lastRow = null, dragging = false;
const clockText = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
const playTime = () => pendingTime ?? audio.currentTime ?? 0;

// Walk the renderer's cursor once to learn where every beat position sits on the page.
function mapScore() {
  steps = [];
  const cursor = renderer?.cursor;
  if (!scoreLoaded || !cursor) return;
  const box = $('score').getBoundingClientRect();
  try {
    cursor.show(); cursor.reset();
    for (let guard = 0; guard < 40000 && !cursor.iterator.EndReached; guard++) {
      const rect = cursor.cursorElement.getBoundingClientRect();
      steps.push({w: cursor.iterator.currentTimeStamp.RealValue, x: rect.left - box.left + rect.width / 2, y: rect.top - box.top, h: rect.height});
      cursor.next();
    }
  } catch (error) { steps = []; }
  try { cursor.hide(); } catch (error) { /* the sheet still works without a playhead */ }
  if (!head) { head = document.createElement('div'); head.className = 'playhead no-print'; head.hidden = true; }
  if (head.parentNode !== $('score')) $('score').appendChild(head);
  lastRow = null; paint();
}
function locate(time) {
  if (!steps.length || !timing) return null;
  const whole = (time - timing.start) / timing.whole;
  let low = 0, high = steps.length - 1;
  while (low < high) { const middle = (low + high + 1) >> 1; if (steps[middle].w <= whole) low = middle; else high = middle - 1; }
  const here = steps[low], next = steps[low + 1];
  let x = here.x;
  if (next && next.y === here.y && next.w > here.w) x += (next.x - here.x) * Math.max(0, Math.min(1, (whole - here.w) / (next.w - here.w)));
  return {x, y: here.y, h: here.h};
}
function keepVisible() {
  const pane = $('result').closest('main');
  const view = pane.getBoundingClientRect(), rect = head.getBoundingClientRect();
  if (rect.top < view.top || rect.bottom > view.bottom - 16) {
    pane.scrollBy({top: rect.top - view.top - view.height * .3, behavior: 'smooth'});
  }
}
function paint() {
  const time = playTime();
  if (!dragging) $('seek').value = time;
  $('playTime').textContent = clockText(time);
  const spot = head && locate(time);
  if (spot) {
    head.style.transform = `translate(${spot.x}px, ${spot.y}px)`; head.style.height = `${spot.h}px`; head.hidden = false;
    if (!audio.paused) {
      if (spot.y !== lastRow) { lastRow = spot.y; keepVisible(); }
      const scroller = document.querySelector('.score-scroll'), view = scroller.getBoundingClientRect(), rect = head.getBoundingClientRect();
      if (rect.left < view.left + 8 || rect.right > view.right - 24) scroller.scrollLeft += rect.left - view.left - 48;
    }
  } else if (head) head.hidden = true;
  if (!audio.paused) requestAnimationFrame(paint);
}

// The same acoustic kit as the practice screen, so the transcription can be heard against the recording.
const KIT = ['kick','snare','side_stick','high_tom','mid_tom','floor_tom','closed_hat','pedal_hat','open_hat','ride','ride_bell','crash','china','splash'];
let kitPlay = null, kitLoading = null;
function ensureSound() {
  if (!audioCtx) {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) return;
    audioCtx = new Context();
    master = audioCtx.createGain(); master.gain.value = .7; master.connect(audioCtx.destination);
  }
  if (audioCtx.state === 'suspended') audioCtx.resume();
  // Hits that fall due while the voices are still being built are skipped.
  kitLoading ??= import('/acoustic-kit.mjs?v=round-k1')
    .then(kit => kit.prepareKit(audioCtx, master, 'acoustic', KIT))
    .then(play => { kitPlay = play; })
    .catch(() => { kitLoading = null; });
}
function resync() {
  const time = playTime();
  hitIndex = hits.findIndex(hit => hit.t >= time - .01);
  if (hitIndex < 0) hitIndex = hits.length;
}
function schedule() {
  if (!overlay || !audioCtx || audio.paused) return;
  const now = audio.currentTime, until = now + .15 * rate;
  while (hitIndex < hits.length && hits[hitIndex].t < until) {
    const hit = hits[hitIndex++];
    if (hit.t >= now - .03) kitPlay?.(hit.note, audioCtx.currentTime + Math.max(0, (hit.t - now) / rate));
  }
}

function setSource(kind) {
  if (audioKind === kind || !currentJob) return;
  pendingTime = playTime(); audioKind = kind;
  audio.src = `/api/jobs/${currentJob}/audio/${kind}`;
  audio.defaultPlaybackRate = rate; audio.playbackRate = rate;
  syncPlay();
}
function seekTo(time) {
  time = Math.max(0, Math.min(Number($('seek').max) || 0, time));
  if (audio.readyState >= 1) audio.currentTime = time;
  else { pendingTime = time; if (!audioKind) { setSource(source === 'off' ? 'original' : source); audio.load(); } }
  resync(); paint();
}
function resetPlayer() {
  audio.pause(); audioKind = null; pendingTime = null;
  audio.removeAttribute('src'); audio.load();
  steps = []; hits = []; timing = null;
  $('play').disabled = true; $('seek').disabled = true; $('seek').value = 0; $('playTime').textContent = '0:00';
  if (head) head.hidden = true;
}
async function loadListening(state) {
  const response = await fetch(`${state.result.events}?v=${state.revision}`, {cache: 'no-store'});
  if (!response.ok) return;
  const data = await response.json(), sixteenth = 15 / state.bpm;
  timing = {start: data.notation.first_beat + (data.notation.lead_in_origin_tick || 0) * sixteenth, whole: 240 / state.bpm};
  hits = data.events.filter(event => KIT.includes(event.instrument))
    .map(event => ({t: timing.start + (event.grid_tick + (event.subtick || 0) / 2) * sixteenth, note: {...event, velocity: event.velocity || 90}}))
    .sort((a, b) => a.t - b.t);
  $('seek').max = state.duration; $('playTotal').textContent = clockText(state.duration);
  $('play').disabled = false; $('seek').disabled = false;
  const stem = state.selected_mode === 'band';
  document.querySelector('#sources [data-source="drums"]').disabled = !stem;
  if (!stem && source === 'drums') chooseSource('original');
  resync(); paint();
}
function chooseSource(kind) {
  source = kind;
  for (const button of $('sources').children) button.setAttribute('aria-pressed', String(button.dataset.source === kind));
  audio.muted = kind === 'off';
  if (kind !== 'off' && audioKind && audioKind !== kind) {
    const playing = !audio.paused;
    setSource(kind);
    if (playing) audio.play().catch(() => {}); else audio.load();
  }
}

$('play').addEventListener('click', () => {
  clearError(); ensureSound();
  if (!audioKind) setSource(source === 'off' ? 'original' : source);
  if (audio.paused) audio.play().catch(() => showError('음원을 재생하지 못했습니다. 다시 눌러 주세요.'));
  else audio.pause();
});
for (const button of $('sources').children) button.addEventListener('click', () => chooseSource(button.dataset.source));
$('overlay').addEventListener('click', () => {
  overlay = !overlay; $('overlay').setAttribute('aria-pressed', String(overlay));
  if (overlay) { ensureSound(); resync(); }
});
$('speed').addEventListener('click', () => {
  rate = SPEEDS[(SPEEDS.indexOf(rate) + 1) % SPEEDS.length];
  audio.defaultPlaybackRate = rate; audio.playbackRate = rate;
  $('speed').textContent = `${rate}×`; resync();
});
$('seek').addEventListener('input', () => { dragging = true; $('playTime').textContent = clockText(Number($('seek').value)); });
$('seek').addEventListener('change', () => { dragging = false; seekTo(Number($('seek').value)); });
$('score').addEventListener('click', event => {
  if (!steps.length || !timing) return;
  const box = $('score').getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top;
  let found;
  for (const step of steps) if (y >= step.y - 12 && y <= step.y + step.h + 12 && step.x <= x + 6) found = step;
  if (found) seekTo(timing.start + found.w * timing.whole);
});
audio.addEventListener('loadedmetadata', () => {
  if (pendingTime != null) { audio.currentTime = pendingTime; pendingTime = null; }
  audio.playbackRate = rate;
});
// Changing the source can swallow the pause event, so the button always mirrors the element itself.
function syncPlay() {
  const playing = !audio.paused;
  $('play').classList.toggle('playing', playing); $('play').setAttribute('aria-label', playing ? '일시정지' : '재생');
  clearInterval(tickTimer);
  if (playing) { resync(); tickTimer = setInterval(schedule, 25); lastRow = null; requestAnimationFrame(paint); }
}
for (const type of ['play', 'pause', 'ended', 'emptied']) audio.addEventListener(type, syncPlay);
audio.addEventListener('seeked', () => { resync(); paint(); });
audio.addEventListener('error', () => { if (audioKind) { audioKind = null; showError('음원을 불러오지 못했습니다. 잠시 뒤 다시 재생해 주세요.'); } });

// ---- Practice check: play the sheet, upload the take, see every note marked on time, early, late or missed. ----
const practiceClient = import('./practice-request.mjs?v=round-ux3');
let practiceRun = 0, practiceRecorder, practiceStream, practiceChunks = [], practiceTimer;
let practiceTake = null, practiceScore = null;

function practiceBusy(text) {
  $('practiceStatus').textContent = text || ''; $('practiceStatus').hidden = !text;
  for (const id of ['practiceRecord', 'practiceFile']) $(id).disabled = !!text;
  $('practicePick').classList.toggle('disabled', !!text);
}
function resetPractice() {
  practiceRun++; practiceTake = null;
  if (practiceRecorder?.state === 'recording') { practiceRecorder.onstop = null; practiceRecorder.stop(); }
  practiceStream?.getTracks().forEach(track => track.stop());
  clearInterval(practiceTimer);
  $('practiceRecording').hidden = true; $('practiceActions').hidden = false; $('practiceRetry').hidden = true;
  practiceBusy('');
}
async function sendPractice(take, run) {
  const client = await practiceClient;
  clearError();
  $('practiceRetry').hidden = true;
  practiceBusy('녹음을 보내고 있어요');
  try {
    const accepted = await client.receivePractice(take);
    const id = accepted.id || take.id;
    client.rememberPractice({job: take.job, id, title: take.title, status: 'pending'});
    if (run === practiceRun) {
      practiceBusy('');
      practiceTake = null;
      location.assign(client.resultAddress(take.job, id));
    }
  } catch (error) {
    if (run !== practiceRun) return;
    practiceBusy(client.uploadError(error));
    const reload = client.scoreChanged(error);
    $('practiceResend').textContent = reload ? '악보 다시 불러오기' : '다시 보내기';
    $('practiceResend').onclick = () => reload ? location.reload() : practiceTake && void sendPractice(practiceTake, practiceRun);
    $('practiceRetry').hidden = false;
    $('practiceFile').disabled = false;
    $('practiceRecord').disabled = false;
    $('practicePick').classList.remove('disabled');
  }
}

async function checkPractice(file, mode = 'file') {
  if (!currentJob || !file) return;
  if (file.size > MAX_BYTES) return showError('파일이 128MB를 넘습니다. 더 짧게 녹음해 주세요.');
  const run = ++practiceRun;
  const job = currentJob, score = practiceScore;
  const client = await practiceClient;
  if (run !== practiceRun) return;
  const bpm = Number(score?.bpm ?? $('bpm').value);
  const take = {job, file, id: client.newPracticeId(), title: score?.title || '연주 점검',
    options: {revision: score?.revision}, metadata: {mode, laps: 1, first_bpm: bpm,
      last_bpm: bpm, silent_ratio: null}};
  practiceTake = take;
  await sendPractice(take, run);
}
$('practiceFile').addEventListener('change', () => { const file = $('practiceFile').files[0]; $('practiceFile').value = ''; checkPractice(file); });
$('practiceRecord').addEventListener('click', async () => {
  clearError();
  try {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('지금 주소로는 녹음할 수 없습니다. https 주소로 접속하거나, 녹음한 파일을 선택해 주세요.');
    audio.pause();
    (await audioSession).forCapture();
    practiceStream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
    const mime = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', 'audio/ogg'].find(type => MediaRecorder.isTypeSupported(type));
    practiceRecorder = new MediaRecorder(practiceStream, mime ? {mimeType: mime} : undefined); practiceChunks = [];
    practiceRecorder.ondataavailable = event => { if (event.data.size) practiceChunks.push(event.data); };
    practiceRecorder.onstop = () => {
      const type = practiceRecorder.mimeType || mime || 'audio/webm';
      const extension = type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : 'webm';
      practiceStream.getTracks().forEach(track => track.stop()); clearInterval(practiceTimer);
      audioSession.then(session => session.forPlayback());
      $('practiceRecording').hidden = true; $('practiceActions').hidden = false;
      checkPractice(new File(practiceChunks, `practice.${extension}`, {type}), 'mic');
    };
    practiceRecorder.start();
    $('practiceRecording').hidden = false; $('practiceActions').hidden = true;
    const began = Date.now();
    const tick = () => { const seconds = Math.floor((Date.now() - began) / 1000); $('practiceTime').textContent = clockText(seconds); };
    tick(); practiceTimer = setInterval(tick, 500);
  } catch (error) {
    practiceStream?.getTracks().forEach(track => track.stop());
    audioSession.then(session => session.forPlayback());
    showError(error.name === 'NotAllowedError' ? '마이크 사용이 허용되지 않았습니다. 브라우저 설정에서 마이크를 허용해 주세요.' : error.message);
  }
});
$('practiceStop').addEventListener('click', () => { if (practiceRecorder?.state === 'recording') practiceRecorder.stop(); });

const restoredJob = new URLSearchParams(location.search).get('job');
if (restoredJob) {
  currentJob = restoredJob;
  setView('working');
  busy(true);
  poll(restoredJob).catch(error => {
    if (currentJob !== restoredJob) return;
    history.replaceState({}, '', location.pathname);
    currentJob = undefined;
    setView('home');
    showError(`이 작업을 열 수 없어요. 파일을 다시 골라 주세요. (${error.message})`);
  }).finally(() => busy(false));
}
