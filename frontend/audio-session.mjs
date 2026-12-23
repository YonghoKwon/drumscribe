// Safari on iPhone and iPad refuses the microphone while the page's audio session is a playback type.
function set(type){
  try{const session=globalThis.navigator?.audioSession;if(session)session.type=type;}catch{}
}
export const forCapture=()=>set('play-and-record');
export const forPlayback=()=>set('playback');
