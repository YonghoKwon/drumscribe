import { useRef, useState, type RefObject } from 'react'
import { ArrowLeftIcon, FileAudioIcon, MicrophoneIcon } from '@phosphor-icons/react'
import { clockText } from '../../frontend/beat-report.mjs'
import { tempoRequest, type TempoRequest } from '../data/tempo'
import { TEMPO_AUDIO_ACCEPT, tempoTone, type TempoAnalysis, type TempoFrame } from '../domain/tempo'
import { RecentTempoChart, TempoResultChart } from '../ui/TempoCharts'
import { useRoute } from '../ui/hooks/route'
import { useTempo, useTempoAudio, useTempoFocus, useTempoScores } from '../ui/hooks/tempo'
import '../styles/tempo.css'

type TempoProps = {
  request?: TempoRequest
  keeps?: boolean
  standalone?: boolean
  scoreId?: string
  scoreTitle?: string
}

type Options = Required<Pick<TempoProps, 'request' | 'keeps' | 'standalone'>> &
  Pick<TempoProps, 'scoreId' | 'scoreTitle'> & { storedId?: string; logId?: string; fileFirst: boolean }

const statusIcon = { good: '●', early: '▲', late: '▼', wait: '○' }

function LiveTempo({ frame, stop, focus }: { frame: TempoFrame; stop: () => void; focus: RefObject<HTMLElement | null> }) {
  const tone = tempoTone(frame)
  const reference = frame.referenceKind === 'target' ? `목표 ${frame.reference}` : frame.referenceKind === 'own'
    ? `내 빠르기 ${frame.reference} 기준` : '기준을 잡는 중'
  return (
    <div className="tempo-live">
      <section className="tempo-stage" data-tone={tone} ref={focus} tabIndex={-1} aria-label="실시간 박자">
        <h1 className="tempo-visually-hidden">실시간 박자 점검</h1>
        <div className="tempo-live-number"><strong className="num">{frame.bpm === null ? '—' : Math.round(frame.bpm)}</strong><span>BPM</span></div>
        <div className="tempo-stage-bottom">
          <p className="tempo-verdict" role="status"><span aria-hidden="true">{statusIcon[tone]} </span>{frame.resting ? '쉬는 중' : frame.label}</p>
          <p>{reference}</p>
        </div>
        {!frame.resting && frame.clickOffsetMs !== null && <p className="tempo-offset">클릭과 {Math.abs(frame.clickOffsetMs)}ms 차이</p>}
      </section>
      <section className="tempo-trace" aria-label="최근 BPM">
        <header className="between"><h2>최근 30초</h2><time className="num" aria-label="녹음 시간">{clockText(frame.elapsed)}</time></header>
        <div className="tempo-card"><RecentTempoChart frame={frame} /></div>
        <p className="muted">초록 띠는 기준에서 ±2% 범위예요. 실시간 BPM은 참고용이고, 끝내면 녹음을 분석해요.</p>
        <button type="button" className="btn tempo-primary" onClick={stop}>끝내고 결과 보기</button>
      </section>
    </div>
  )
}

function TempoAudio({ file, recordingId, spots = [] }: {
  file?: File
  recordingId?: string
  spots?: TempoAnalysis['report']['spots']
}) {
  const { player, download, listen } = useTempoAudio(file, recordingId)
  const [error, setError] = useState('')
  const available = file || recordingId
  return (
    <>
      {available && <div className="tempo-audio">
        <audio ref={player} aria-label="박자 점검 녹음" controls preload="metadata" onError={() => setError('녹음 소리를 읽지 못했어요.')} />
        <a className="btn" ref={download} download={file?.name || true}>녹음 내려받기</a>
        {error && <p role="status">{error}</p>}
      </div>}
      {spots.length > 0 && <section className="tempo-spots">
        <h2>다시 들어볼 구간</h2>
        <ul>{spots.map(spot => <li className="between" key={`${spot.start}-${spot.end}`}>
          <span>{spot.label}</span>
          {available && <button type="button" className="btn" aria-label={`${spot.label} 듣기`} onClick={() => {
            void listen(spot.start).catch(() => setError('이 녹음을 재생하지 못했어요.'))
          }}>듣기</button>}
        </li>)}</ul>
      </section>}
    </>
  )
}

function TempoResult({ analysis, keeps }: { analysis: TempoAnalysis; keeps: boolean }) {
  const { report, file, recordingId } = analysis
  const reference = report.reference_kind === 'score' ? '악보' : report.reference_kind === 'target' ? `목표 ${report.reference}` : '내 빠르기'
  return (
    <>
      <section className="tempo-card tempo-summary">
        <div className="tempo-result-number"><strong className="num">{report.bpm_average}</strong> 평균 BPM</div>
        <p>{report.message}</p>
        {report.score && <p className="muted">{report.score.title} · {report.score.message}</p>}
        <dl>
          <div><dt>빠르기 유지</dt><dd><strong>{report.keep.label}</strong> · {reference} ±2% 안 {report.keep.percent}%</dd></div>
          <div><dt>박자 고르기</dt><dd><strong>{report.even.label}</strong> · 내 박에서 보통 {report.even.ms}ms 차이</dd></div>
          <div><dt>처음과 끝</dt><dd><strong>{report.trend.label}</strong> · {report.trend.first_bpm} → {report.trend.last_bpm} BPM</dd></div>
        </dl>
      </section>
      <section className="tempo-card tempo-result-graph">
        <h2>전체 BPM 흐름</h2>
        <TempoResultChart report={report} />
      </section>
      <TempoAudio file={file} recordingId={keeps ? recordingId : undefined} spots={report.spots} />
    </>
  )
}

function TempoPage({ request, keeps, standalone, storedId, logId, fileFirst, scoreId, scoreTitle }: Options) {
  const session = useTempo(request, keeps, storedId, logId)
  const { view } = session
  const choices = useTempoScores(request, keeps && !standalone && !scoreId)
  const fileInput = useRef<HTMLInputElement>(null)
  const { heading, fileButton } = useTempoFocus(view.phase, fileFirst)
  const [target, setTarget] = useState('100')
  const [meter, setMeter] = useState(4)
  const [click, setClick] = useState(false)
  const [pickedScore, setPickedScore] = useState('')

  function begin(file?: File) {
    const bpm = target === '' ? null : Number(target)
    if (bpm !== null && (!Number.isFinite(bpm) || bpm < 20 || bpm > 400)) {
      session.error('목표 BPM은 20~400 사이로 넣어 주세요.')
      return
    }
    const choice = choices.find(row => row.id === pickedScore)
    const settings = { target: bpm, meter, click: click && bpm !== null, scoreId: scoreId || choice?.id, title: scoreTitle || choice?.title || '악보 없이' }
    if (file) session.file(file, settings)
    else session.start(settings)
  }

  if (view.phase === 'recording') return <LiveTempo frame={view.frame} stop={session.stop} focus={heading} />
  const startTitle = standalone ? '박자 점검' : '악보 없이 박자만 보기'
  const title = view.phase === 'result' ? '박자 점검 결과' : view.phase === 'failed' ? '분석하지 못했어요'
    : view.phase === 'stored' ? '보관한 녹음 점검' : startTitle
  const busy = view.phase === 'starting' || view.phase === 'analysing' || (view.phase === 'result' && view.saving)
  const fromRecords = storedId || logId
  return (
    <div className={busy ? 'tempo tempo-active stack' : 'tempo stack'}>
      {!standalone && !busy && <a className="tempo-back" href={fromRecords ? '#/records' : '#/practice'}><ArrowLeftIcon size={18} aria-hidden="true" />{fromRecords ? '기록' : '연습'}</a>}
      <header ref={heading} tabIndex={-1}><h1>{title}</h1></header>
      {view.phase === 'setup' && <>
        <div className="tempo-card tempo-setup">
          <div className="tempo-settings">
            <label htmlFor="tempo-target">목표 BPM <input id="tempo-target" type="number" inputMode="decimal" min="20" max="400" step="any" value={target} onChange={event => setTarget(event.target.value)} /></label>
            <label htmlFor="tempo-meter">한 마디에
              <select id="tempo-meter" value={meter} onChange={event => setMeter(Number(event.target.value))}>
                {Array.from({ length: 12 }, (_, i) => <option key={i + 1} value={i + 1}>{i + 1}박</option>)}
              </select>
            </label>
            <label className="tempo-check"><input type="checkbox" checked={click && target !== ''} disabled={target === ''} onChange={event => setClick(event.target.checked)} /> 메트로놈 클릭</label>
          </div>
          <p className="muted">목표 BPM을 비우면 내가 친 빠르기를 기준으로 봐요.</p>
          {!scoreId && choices.length > 0 && <label className="tempo-score" htmlFor="tempo-score">분석에 맞춰 볼 악보
            <select id="tempo-score" value={pickedScore} onChange={event => setPickedScore(event.target.value)}>
              <option value="">악보 없이</option>
              {choices.map(row => <option key={row.id} value={row.id}>{row.title}</option>)}
            </select>
          </label>}
        </div>
        {view.error && <p className="tempo-error" role="alert">{view.error}</p>}
        <div className="tempo-actions">
          <button type="button" className={`btn${fileFirst ? '' : ' tempo-primary'}`} onClick={() => begin()}><MicrophoneIcon aria-hidden="true" size={20} />마이크로 시작</button>
          <button type="button" ref={fileButton} className={`btn${fileFirst ? ' tempo-primary' : ''}`} onClick={() => fileInput.current?.click()}><FileAudioIcon aria-hidden="true" size={20} />녹음 파일로 점검</button>
          <input ref={fileInput} type="file" accept={TEMPO_AUDIO_ACCEPT} hidden onChange={event => {
            const file = event.currentTarget.files?.[0]
            event.currentTarget.value = ''
            if (file) begin(file)
          }} />
        </div>
      </>}
      {view.phase === 'starting' && <>
        <p role="status">마이크를 연결하고 있어요.</p>
        <div className="tempo-actions"><button type="button" className="btn" onClick={session.stop}>취소</button></div>
      </>}
      {view.phase === 'opening' && <p role="status">박자 기록을 불러오고 있어요.</p>}
      {view.phase === 'stored' && <>
        <p>{view.take.settings.title} · {view.take.settings.target ? `목표 ${view.take.settings.target} BPM` : '내 빠르기 기준'}</p>
        <TempoAudio recordingId={view.take.id} />
        <div className="tempo-actions"><button type="button" className="btn tempo-primary" onClick={session.retry}>보관한 녹음 분석</button></div>
      </>}
      {view.phase === 'analysing' && <>
        <p role="status">{view.message}</p>
        <div className="tempo-actions"><button type="button" className="btn" onClick={session.cancel}>결과 확인 중지</button></div>
      </>}
      {view.phase === 'failed' && <>
        <p role="alert" className="tempo-error">{view.error}</p>
        {view.notice && <p>{view.notice}</p>}
        {view.take.file ? view.take.file.size > 44 && <TempoAudio file={view.take.file} /> : <TempoAudio recordingId={view.take.id} />}
        <div className="tempo-actions">
          <button type="button" className="btn tempo-primary" onClick={session.retry}>같은 녹음 다시 분석</button>
          <button type="button" className="btn" onClick={session.reset}>새 점검 시작</button>
        </div>
      </>}
      {view.phase === 'result' && <>
        {view.notice && <p role="status">{view.notice}</p>}
        <TempoResult analysis={view.analysis} keeps={keeps} />
        {view.error && <p className="tempo-error" role="alert">{view.error}</p>}
        <div className="tempo-actions">
          {view.saving && <p role="status">박자 기록을 저장하고 있어요.</p>}
          {!view.saving && <button type="button" className="btn tempo-primary" onClick={session.reset}>다시 점검하기</button>}
          {view.saveFailed && <button type="button" className="btn" onClick={session.retrySave}>기록 다시 저장</button>}
          {!standalone && keeps && !view.saving && <a className="btn" href="#/records">기록 보기</a>}
        </div>
      </>}
    </div>
  )
}

export function Tempo({ request = tempoRequest, keeps = true, standalone = false, scoreId, scoreTitle }: TempoProps = {}) {
  const route = useRoute()
  const query = new URLSearchParams(route.split('?')[1])
  const storedId = keeps && !standalone ? query.get('record') || undefined : undefined
  const logId = keeps && !standalone ? query.get('log') || undefined : undefined
  return <TempoPage key={storedId || logId} {...{ request, keeps, standalone, storedId, logId, scoreId, scoreTitle }} fileFirst={query.get('source') === 'file'} />
}
