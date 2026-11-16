'use strict';
const $ = id => document.getElementById(id);
let selectedFile, recorder, chunks = [], stream, currentJob, renderer;
const stages = {uploading:'업로드 중',queued:'작업 대기 중',decoding:'음원 디코딩 중',separating:'밴드에서 드럼 분리 중',transcribing:'드럼 이벤트 채보 중',tracking_beats:'박자 추적 중',notating:'악보 생성 중',done:'악보 준비 완료'};
function showError(message){$('error').textContent=message;$('error').hidden=false;}
function clearError(){$('error').hidden=true;}
function busy(value){for(const id of ['audioFile','mode','record','submit'])$(id).disabled=value;}
async function jsonRequest(url,options){const response=await fetch(url,options);const data=await response.json();if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));return data;}
$('audioFile').addEventListener('change',()=>{selectedFile=$('audioFile').files[0];$('fileName').textContent=selectedFile?selectedFile.name:'선택된 파일 없음';});
$('record').addEventListener('click',async()=>{
  clearError();
  try{
    if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw new Error('이 브라우저에서는 녹음할 수 없습니다. HTTPS로 접속하거나 파일을 올려 주세요.');
    stream=await navigator.mediaDevices.getUserMedia({audio:true});
    const mime=['audio/mp4','audio/webm;codecs=opus','audio/webm','audio/ogg'].find(x=>MediaRecorder.isTypeSupported(x));
    recorder=new MediaRecorder(stream,mime?{mimeType:mime}:undefined);chunks=[];
    recorder.ondataavailable=event=>{if(event.data.size)chunks.push(event.data);};
    recorder.onstop=()=>{const type=recorder.mimeType||mime||'audio/webm';const extension=type.includes('mp4')?'m4a':type.includes('ogg')?'ogg':'webm';selectedFile=new File(chunks,`recording.${extension}`,{type});$('fileName').textContent=`녹음 파일 (${Math.round(selectedFile.size/1024)} KiB)`;stream.getTracks().forEach(x=>x.stop());busy(false);$('stop').disabled=true;$('status').textContent='녹음 완료. 악보 만들기를 누르세요.';};
    recorder.start();busy(true);$('stop').disabled=false;$('status').textContent='녹음 중… 끝내기를 눌러 파일을 만드세요.';
  }catch(error){stream?.getTracks().forEach(x=>x.stop());busy(false);showError(error.message);}
});
$('stop').addEventListener('click',()=>{if(recorder?.state==='recording')recorder.stop();});
async function draw(state){
  const response=await fetch(`${state.result.musicxml}?v=${state.revision}`,{cache:'no-store'});
  if(!response.ok)throw new Error('MusicXML을 불러오지 못했습니다.');
  if(!window.opensheetmusicdisplay)throw new Error('악보 표시 도구를 불러오지 못했습니다. 서버의 vendor 파일을 확인하세요.');
  if(!renderer)renderer=new opensheetmusicdisplay.OpenSheetMusicDisplay($('score'),{autoResize:true,backend:'svg',drawTitle:true,pageFormat:'A4_P'});
  $('score').hidden=false;await renderer.load(await response.text());renderer.render();$('empty').hidden=true;$('print').disabled=false;
  $('scoreInfo').textContent=`${state.measure_count}마디 · ${state.bpm.toFixed(2)} BPM · 첫 박 ${state.first_beat.toFixed(3)}초 · 표기 밖 ${state.omitted_events}개 · 동일 칸 합침 ${state.merged_events}개`;
}
function links(state){$('xmlLink').href=state.result.musicxml;$('jsonLink').href=state.result.events;for(const id of ['xmlLink','jsonLink']){ $(id).hidden=false;$(id).setAttribute('download','');}}
async function poll(id){
  for(;;){
    const state=await jsonRequest(`/api/jobs/${id}`);
    if(id!==currentJob)return;
    $('status').textContent=`${stages[state.stage]||state.stage} · ${state.progress}%`;$('progress').value=state.progress;
    if(state.status==='failed')throw new Error(state.error||'분석에 실패했습니다.');
    if(state.status==='done'){
      $('bpm').value=state.bpm.toFixed(2);$('firstBeat').value=state.first_beat.toFixed(3);$('firstBeat').max=state.duration;
      for(const name of ['bpm','firstBeat','rescore'])$(name).disabled=false;
      links(state);await draw(state);return;
    }
    await new Promise(resolve=>setTimeout(resolve,800));
  }
}
$('uploadForm').addEventListener('submit',async event=>{
  event.preventDefault();clearError();
  if(!selectedFile)return showError('파일을 선택하거나 녹음해 주세요.');
  if(selectedFile.size>128*1024*1024)return showError('파일 크기는 최대 128 MiB입니다.');
  busy(true);for(const id of ['bpm','firstBeat','rescore','print'])$(id).disabled=true;
  $('score').hidden=true;$('empty').hidden=false;$('empty').textContent='분석이 끝나면 악보가 표시됩니다.';
  for(const id of ['xmlLink','jsonLink'])$(id).hidden=true;
  $('status').textContent='업로드 중…';$('progress').value=0;
  try{const data=new FormData();data.append('file',selectedFile);data.append('mode',$('mode').value);const job=await jsonRequest('/api/jobs',{method:'POST',body:data});currentJob=job.id;await poll(job.id);}catch(error){showError(error.message);}finally{busy(false);}
});
$('gridForm').addEventListener('submit',async event=>{
  event.preventDefault();clearError();if(!currentJob)return;
  $('rescore').disabled=true;
  try{const state=await jsonRequest(`/api/jobs/${currentJob}/notation`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({bpm:Number($('bpm').value),first_beat:Number($('firstBeat').value)})});await draw(state);$('status').textContent='박자 보정 완료 · 원시 채보 유지';}catch(error){showError(error.message);}finally{$('rescore').disabled=false;}
});
$('print').addEventListener('click',()=>window.print());
