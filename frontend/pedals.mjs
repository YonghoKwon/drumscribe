const defaults={left:'previous',right:'next'};
const labels={previous:'이전 마디',next:'다음 마디',toggle:'시작 / 끝내기',restart:'반복 다시 시작'};
const storageKey='drumscribe.pedals';
export function pedalAction(event,settings){
  if(event.repeat||event.isComposing||event.altKey||event.ctrlKey||event.metaKey||
     event.target?.isContentEditable||event.target?.closest?.('input,textarea,select,[role="textbox"]'))return;
  if(['ArrowLeft','ArrowUp','PageUp'].includes(event.key))return settings.left;
  if(['ArrowRight','ArrowDown','PageDown'].includes(event.key))return settings.right;
  if(event.key===' '||event.key==='Enter')return 'toggle';
}
export function pedalSettings(storage,change){
  try{
    if(change)storage.setItem(storageKey,JSON.stringify(change));
    const saved=JSON.parse(storage.getItem(storageKey))||{};
    return Object.fromEntries(Object.entries(defaults).map(([side,value])=>
      [side,Object.hasOwn(labels,saved[side])?saved[side]:value]));
  }catch{return {...defaults};}
}
export function attachPedals(sheet,perform){
  let storage;
  try{storage=window.localStorage;}catch{}
  let settings=pedalSettings(storage);
  const field=document.createElement('fieldset');
  field.innerHTML='<legend>페달 동작</legend><p class="hint">Space·Enter로 시작하거나 끝냅니다. 설정 창에서 페달 키를 눌러 확인하세요.</p>';
  const selects={};
  function refresh(){for(const side of Object.keys(selects))selects[side].value=settings[side];}
  for(const [side,name] of [['left','왼쪽 페달'],['right','오른쪽 페달']]){
    const label=document.createElement('label');label.className='row';label.textContent=name;
    const select=document.createElement('select');selects[side]=select;
    for(const [key,text] of Object.entries(labels))select.add(new Option(text,key));
    select.onchange=()=>{settings=pedalSettings(storage,{...settings,[side]:select.value});refresh();};
    label.append(select);field.append(label);
  }
  refresh();const test=document.createElement('button');test.type='button';test.className='btn';test.textContent='페달 눌러 보기';
  const status=document.createElement('output');status.setAttribute('aria-live','polite');field.append(test,status);
  sheet.querySelector('.sheet-body').append(field);
  document.addEventListener('keydown',event=>{
    const action=pedalAction(event,settings);if(!action)return;
    if(sheet.open){
      if(event.target!==test&&event.target?.closest?.('button')&&[' ','Enter'].includes(event.key))return;
      event.preventDefault();status.textContent=(event.key===' '?'Space':event.key)+' · '+labels[action];return;
    }
    if(document.querySelector('dialog[open]'))return;
    event.preventDefault();perform(action);
  });
}
