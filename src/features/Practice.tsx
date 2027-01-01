import { useState } from 'react'
import { FileAudioIcon, MicrophoneIcon, PlayIcon } from '@phosphor-icons/react'
import { getSelectedMicrophone, setSelectedMicrophone } from '../audio/calibration'
import type { Options } from '../audio/session'
import type { Take, Upload } from '../data/practice'
import { example, selectPart, type Part, type Mode } from '../domain/practice'
import { writePref } from '../data/prefs'
import { autoCheck, useScores, type useSession, useTake } from '../ui/hooks/practice'
import { PracticeStage } from '../ui/PracticeStage'
import { KitSettings } from './Pages'

const rangeLabel = ({ first, last }: Part) => first === last ? `${first}마디` : `${first}–${last}마디`

function Recording({ take, remove, send, upload }: { take: Take; remove: () => void; send: () => void; upload?: Upload }) {
  const { player, download } = useTake(take)
  const { pending, error, result } = upload ?? {}
  const { score, part } = take.selection
  const [asking, setAsking] = useState(false)
  return <article className="practice-card">
    <h2>{take.mode === 'mic' ? '녹음한 연주' : take.file.name}</h2>
    <p>{score.title} · {rangeLabel(part)}</p>
    {take.laps && <p className="muted">전체 녹음 중 {take.laps}회차를 기준으로 점검해요.</p>}
    <audio controls ref={player} aria-label="연주 다시 듣기" />
    <div className="actions">
      <a ref={download} className="btn" download={take.file.name}>녹음 저장</a>
      {score.id && (result ? <a className="btn primary" href={result}>점검 결과 열기</a> :
        <button type="button" className="btn primary" disabled={pending} onClick={() => void send()}>{pending ? '접수 중' : 'PC로 보내 정밀 점검'}</button>)}
      {asking ? <><button className="btn" onClick={remove}>목록에서 삭제</button><button className="btn" onClick={() => setAsking(false)}>취소</button></> :
        <button className="btn" disabled={pending} onClick={() => setAsking(true)}>지우기</button>}
    </div>
    {error && <p role="alert">{error}</p>}
    <p className="muted">페이지를 닫으면 여기 있는 녹음은 사라져요. {score.id ? '정밀 점검은 이 PC 서버에서 처리합니다.' : '예시 리듬은 실시간 확인만 지원해요.'}</p>
  </article>
}

export function Practice({ session, route, consumeRetry }: { session: ReturnType<typeof useSession>; route: string; consumeRetry: () => { repeat: boolean } | null }) {
  const [options, setOptions] = useState<Options>({ kind: 'acoustic', click: false, offset: 0 })
  const { choices, selection, load, setSelection, pending, notice } = useScores(route, next => {
    const retry = consumeRetry()
    if (retry) void session.start(next, 'mic', { ...options, repeat: retry.repeat })
  })
  const { score, part, reason } = selection
  const [device, setDevice] = useState(getSelectedMicrophone)
  const [deviceError, setDeviceError] = useState('')
  const [range, setRange] = useState(false)
  const [sound, setSound] = useState(false)
  const [auto, setAuto] = useState(autoCheck)
  const [settings, setSettings] = useState(false)
  const busy = pending || session.calibrating

  if (session.mode) return <PracticeStage selection={selection} mode={session.mode} frame={session.frame} stop={session.stop} />

  function start(mode: Mode, source?: File) {
    if (!busy) void session.start(selection, mode, options, source)
  }

  return <div className="stack practice">
    <div className="between">
      <h1>연습</h1>
      <a className="practice-link" href="#/tempo">악보 없이 박자만</a>
    </div>
    {session.message && <p className="practice-message" role="status">{session.message}</p>}
    {session.calibrating && <button className="btn" onClick={session.cancel}>보정 취소</button>}
    {session.takes.map(take => <Recording key={take.id} take={take} upload={session.uploads[take.id]} send={() => void session.send(take)} remove={() => session.remove(take)} />)}
    <section className="practice-card" aria-label="연습 준비">
      <div className="between">
        <label htmlFor="score-choice" className="muted">{reason ? '이어서 연습' : '연습할 악보'}</label>
        <a href="#/scores/add" className="practice-link">악보 더하기</a>
      </div>
      <select id="score-choice" value={score.id} disabled={busy} onChange={event => void load(choices.find(row => row.id === event.target.value) ?? example)}>
        <option value="">예시 리듬</option>
        {choices.map(row => <option key={row.id} value={row.id}>{row.title}</option>)}
      </select>
      {reason && <p className="focus">{reason}</p>}
      <p className="part-line"><b>{rangeLabel(part)}</b> · {part.bpm} BPM <span className="muted">악보 {score.bars[part.first - 1]!.bpm}</span></p>
      <div className="actions">
        <button type="button" className="btn primary" disabled={busy} onClick={() => start('mic')}><MicrophoneIcon aria-hidden="true" size={22} />마이크로 시작</button>
        <button type="button" className="btn" disabled={busy} onClick={() => start('listen')}><PlayIcon weight="fill" aria-hidden="true" />악보 듣기</button>
        <label className="btn file-choice"><FileAudioIcon size={21} aria-hidden="true" />녹음 파일로 점검
        <input disabled={busy} aria-label="녹음 파일로 점검" type="file" accept="audio/*,.m4a,.webm,.mp4" onChange={event => {
          const selected = event.target.files?.[0]
          event.target.value = ''
          if (selected) start('file', selected)
        }} /></label>
      </div>
      <p className="muted">마이크는 준비 한 마디 뒤에 시작하고, 구간을 다 치고 멈추면 저절로 끝나요. 클릭이 녹음되지 않도록 헤드폰을 써 주세요.</p>
      <details open={range} onToggle={event => setRange(event.currentTarget.open)}>
        <summary>마디와 빠르기 바꾸기</summary>
        {range && <form className="range-fields" key={score.id} onSubmit={event => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          const first = Number(data.get('first'))
          const last = Number(data.get('last'))
          setSelection({ score, part: selectPart(score, first, Math.max(first, last), Number(data.get('bpm'))) })
          setRange(false)
        }}>
          <label>시작 마디<input type="number" min="1" max={score.bars.length} name="first" defaultValue={part.first} required /></label>
          <label>끝 마디<input type="number" min="1" max={score.bars.length} name="last" defaultValue={part.last} required /></label>
          <label>목표 BPM<input type="number" min="20" max="400" step="any" name="bpm" defaultValue={part.bpm} required /></label>
          <button className="btn" disabled={busy}>구간 적용</button>
        </form>}
      </details>
      <details open={sound} onToggle={event => { setSound(event.currentTarget.open); if (event.currentTarget.open) session.refreshDevices() }}>
        <summary>소리와 마이크 설정</summary>
        {sound && <fieldset className="sound-settings" disabled={busy}>
          <label>드럼 소리<select value={options.kind} onChange={event => setOptions({ ...options, kind: event.target.value === 'simple' ? 'simple' : 'acoustic' })}><option value="acoustic">어쿠스틱</option><option value="simple">간단한 소리</option></select></label>
          <label><input type="checkbox" checked={options.click} onChange={event => setOptions({ ...options, click: event.target.checked })} /> 연습 중 메트로놈</label>
          <label><input type="checkbox" checked={auto} onChange={event => { setAuto(event.target.checked); writePref('practice.autoCheck', event.target.checked) }} /> 끝나면 바로 정밀 점검</label>
          <label>녹음 파일 시작 위치(초)<input type="number" min="0" step="0.1" defaultValue={options.offset} onChange={event => setOptions({ ...options, offset: Math.max(0, event.target.valueAsNumber || 0) })} /></label>
          <label>마이크<select value={device} onChange={event => {
            try { setSelectedMicrophone(event.target.value); setDevice(event.target.value); setDeviceError('') }
            catch { setDeviceError('마이크 설정을 저장하지 못했어요.') }
          }}>{session.devices.map(input => <option key={input.deviceId} value={input.deviceId}>{input.label}</option>)}</select></label>
          {deviceError && <p role="alert">{deviceError}</p>}
          <p>자동 보정은 스피커를 켜 주세요. 수동 보정은 헤드폰으로 준비 2박을 듣고 8번 쳐 주세요.</p>
          <div className="actions">
            <button className="btn" onClick={() => void session.adjust('auto')}>자동 지연 보정</button>
            <button className="btn" onClick={() => void session.adjust('manual')}>수동 지연 보정</button>
            <button className="btn" onClick={() => void session.adjust('levels')}>소리 크기 맞추기</button>
            <button className="btn" onClick={() => void session.adjust('reset')}>보정 지우기</button>
          </div>
        </fieldset>}
      </details>
      {notice && <div className="between"><p className="muted">{notice}</p><button className="btn" disabled={busy} onClick={() => void load()}>다시 연결</button></div>}
    </section>
    <details className="kit-settings" open={settings} onToggle={e => setSettings(e.currentTarget.open)}>
      <summary>드럼 그림 설정</summary>
      {settings && <KitSettings />}
    </details>
    <a href={score.id ? '/live.html?job=' + score.id : '/live.html'} className="practice-link">기존 연주 점검 열기</a>
  </div>
}
