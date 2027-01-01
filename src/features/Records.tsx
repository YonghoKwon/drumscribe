import { useId, useRef } from 'react'
import { ArrowLeftIcon, ChartBarIcon, MetronomeIcon, WaveformIcon } from '@phosphor-icons/react'
import { isRecordId, recordedSound, type BeatRecord, type PracticeLog, type PracticeReport, type Recommendation } from '../data/records'
import { useHistory, usePracticeResult, useRecordingDownload, useReplayScore } from '../ui/hooks/records'
import '../styles/records.css'

const range = (first: number, last: number) => first === last ? `${first}마디` : `${first}–${last}마디`
const number = (value: number) => Math.round(value * 10) / 10
const percent = (ratio: number) => `${Math.floor(ratio * 100 + 1e-9)}%`
const practiceLink = (job: string, first: number, last: number, bpm: number) => `#/practice/${job}/${first}/${last}/${number(bpm)}/mic`
const dateFormat = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })
function SavedDate({ date }: { date: string }) {
  const value = new Date(date)
  return Number.isFinite(value.getTime()) ? <time dateTime={date}>{dateFormat.format(value)}</time> : <>날짜 미상</>
}
const timing = {
  early: ['▲', '빠름'], late: ['▼', '늦음'], missed: ['○', '안 침'],
  ok: ['●', '맞음'], rest: ['·', '쉼'], unclear: ['', '판단 어려움'], not_played: ['', '연주하지 않은 구간'],
}

function Back() {
  return <a className="record-back" href="#/records"><ArrowLeftIcon aria-hidden="true" size={20} /> 기록</a>
}

function ErrorNotice({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="record-panel record-note">
    <p role="alert">{message}</p>
    {retry && <button className="btn" type="button" onClick={retry}>다시 불러오기</button>}
  </div>
}

function MeasureLine({ report }: { report: PracticeReport }) {
  const pattern = useId()
  const measures = report.measures
  if (!measures?.length) return null
  const step = 320 / measures.length
  const highs = { early: 14, late: 66, missed: 40, ok: 40, rest: 40, unclear: 40, not_played: 40 }
  return <section className="record-panel record-note">
    <h2>마디별 결과</h2>
    <svg className="record-lane" viewBox="0 0 320 80" preserveAspectRatio="none" aria-hidden="true">
      <defs><pattern id={pattern} width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <path d="M0 0V5" className="record-hatch" />
      </pattern></defs>
      <path d="M0 40H320" className="record-axis" />
      {measures.map(({ bar, state }, index) => {
        const x = index * step
        const y = highs[state]
        if (state === 'unclear') return <rect key={bar} x={x} width={step} height="80" fill={`url(#${pattern})`} />
        if (state === 'not_played') return null
        if (state === 'missed') return <circle key={bar} className="record-missed" cx={x + step / 2} cy="40" r={Math.min(4, step / 2)} />
        return <path key={bar} className={`record-mark record-${state}`} d={`M${x} 40L${x + step / 2} ${y}L${x + step} 40`} />
      })}
    </svg>
    <div className="between muted"><span>{report.start_bar}마디</span><span>{report.end_bar}마디</span></div>
    {report.excluded_measures > 0 && <p className="muted">빗금으로 표시한 {report.excluded_measures}마디는 판단하기 어려워서 맞은 비율에서 뺐어요.</p>}
    <details>
      <summary>마디별 판정 읽기</summary>
      <ul className="record-measures">
        {measures.map(({ bar, state }) => <li key={bar}>{bar}마디 <strong>{timing[state][1]}</strong></li>)}
      </ul>
    </details>
  </section>
}

function RecordingDownload({ file }: { file: File }) {
  const link = useRecordingDownload(file)
  return <a ref={link} className="btn" download={file.name}>녹음 저장</a>
}

function PracticeResult({ job, practice, recording }: { job: string; practice: string; recording?: File }) {
  const { data, error, reload } = usePracticeResult(job, practice)
  const replay = useReplayScore(job)
  const result = data?.result
  const report = result?.report
  const score = replay.data
  const title = data?.title || score?.title || '연주 점검'
  const save = recording && <RecordingDownload file={recording} />
  if (error || data?.status === 'failed' || (data?.status === 'done' && !report)) return <div className="records stack">
    <Back />
    <h1>{title}</h1>
    <ErrorNotice message={error || '연주 점검 결과를 만들지 못했어요.'} retry={error ? reload : undefined} />
    <div className="record-actions">
      {score && data && <a className="btn record-primary" href={practiceLink(job, data.start_bar ?? 1, data.end_bar ?? score.bars.length, data.start_bpm ?? score.bars[0]!.bpm)}>처음부터 다시</a>}
      {save}
    </div>
  </div>

  if (!report) {
    const progressText = data?.status === 'queued' ? '다른 점검이 끝나기를 기다려요.' : '녹음을 점검하고 있어요.'
    return <div className="records stack">
      <Back />
      <h1>{title}</h1>
      <div className="record-panel record-note">
        <p role="status">{progressText}</p>
        <progress aria-label="연주 점검 진행률" max={100} value={data?.progress} />
      </div>
      {save}
    </div>
  }

  const changed = score && result?.score_revision !== undefined && score.revision !== result.score_revision
  const retry = score && !changed
  const cards = report.cards ?? []
  const slowBpm = (card: Recommendation) => {
    const start = score?.bars[card.practice_range.start_bar - 1]?.bpm
    const original = score?.bars[report.start_bar - 1]?.bpm
    return Math.min(400, Math.max(20, Math.round(report.target_bpm * (start && original ? start / original : 1) * 7) / 10))
  }
  function repeat(card: Recommendation) {
    const { start_bar, end_bar } = card.practice_range
    return <a className="btn record-primary" data-repeat="true" href={practiceLink(job, start_bar, end_bar, slowBpm(card))}>
      {range(start_bar, end_bar)} {slowBpm(card)} BPM으로 반복
    </a>
  }
  return <div className="records stack">
    <header className="record-note">
      <div className="between"><Back /><span className="muted">최종 결과</span></div>
      <h1>{report.headline}</h1>
      <p className="record-focus">{report.focus}</p>
      <p className="muted">{title} · {range(report.start_bar, report.end_bar)} · 목표 {number(report.target_bpm)} BPM · 연주 {number(report.played_bpm)} BPM</p>
      {report.ended_early && report.last_played_bar !== null && <p>{report.last_played_bar}마디까지 쳤어요.</p>}
    </header>
    <div className="record-result">
      <section className="record-panel record-note" aria-label="연주 점수">
        <div className="record-score"><strong className="num">{report.ok_ratio === null ? '—' : percent(report.ok_ratio)}</strong><span>맞음</span></div>
        <ul className="record-issues">
          {(['early', 'late', 'missed'] as const).map(issue => <li key={issue} className={`record-issue-${issue}`}>
            <span aria-hidden="true">{timing[issue][0]}</span> {timing[issue][1]} <b>{report.counts[issue]}</b>
          </li>)}
        </ul>
      </section>
      <MeasureLine report={report} />
      {cards.length > 0 && <section className="record-note">
        <h2>먼저 연습할 곳</h2>
        <ul className="record-panel record-list">
          {cards.map((card, index) => <li key={card.start_bar} className="record-row">
            <div>
              <strong>{range(card.start_bar, card.end_bar)}</strong>
              <p className="muted">{card.reason}</p>
            </div>
            {index > 0 && retry && repeat(card)}
          </li>)}
        </ul>
      </section>}
    </div>
    {changed && <p role="status">결과를 저장한 뒤 악보가 바뀌었어요.</p>}
    {replay.error && <p className="muted">연습에 사용할 악보를 불러오지 못했어요.</p>}
    <div className="record-actions">
      {retry && cards[0] && repeat(cards[0])}
      {retry && <a className={`btn${cards.length ? '' : ' record-primary'}`} href={practiceLink(job, report.start_bar, report.end_bar, report.target_bpm)}>처음부터 다시</a>}
      <a className="btn" href={`#/scores/${job}`}>악보에서 보기</a>
      {save}
    </div>
  </div>
}

function savedSound(row: PracticeLog, sounds: Set<string>) {
  const id = row.kind === 'recording' ? row.id : row.kind === 'analysis' ? row.recording_id : undefined
  return id && isRecordId(id) && sounds.has(id) ? id : undefined
}

function EntrySummary({ row }: { row: PracticeLog }) {
  if (row.kind === 'analysis') return <p className="muted">평균 {number(row.bpm_average)} BPM · ±2% 안 {Math.round(row.keep_ratio * 100)}% · {row.even_label}</p>
  if (row.kind === 'recording') return <p className="muted">결과가 없는 녹음 · {row.name}</p>
  const accuracy = row.ok_ratio === null ? '판단하기 어려워요' : `맞음 ${(row.ok_ratio * 100).toFixed(1)}%`
  if (row.kind === 'practice') return <p className="muted">{range(row.start_bar, row.end_bar)} · {row.laps}회 · {accuracy} · {number(row.first_bpm)} → {number(row.last_bpm)} BPM</p>
  return <p className="muted">{range(row.start_bar, row.end_bar)} · 목표 {number(row.target_bpm)} BPM · {accuracy} · 평균 {number(row.mean_ms)}ms · {number(row.tempo_start)} → {number(row.tempo_end)} BPM
    {row.silent_ratio != null && ` · 끊김 맞음 ${percent(row.silent_ratio)}`}
  </p>
}

function HistoryList() {
  const { data, error, reload, deleting, action, remove } = useHistory()
  const title = useRef<HTMLHeadingElement>(null)
  return <div className="records stack">
    <h1 ref={title} tabIndex={-1}>기록</h1>
    {error && <ErrorNotice message={error} retry={reload} />}
    {!data && !error && <p role="status">저장된 기록을 불러오고 있어요.</p>}
    {data?.soundsUnavailable && <p role="status">보관한 녹음 목록을 불러오지 못했어요. <button className="btn" type="button" onClick={reload}>다시 불러오기</button></p>}
    {data?.rows.length === 0 && <p>아직 저장된 연습이 없어요.</p>}
    <p className={action.message ? '' : 'record-sr-only'} role={action.failed ? 'alert' : 'status'}>{action.message}</p>
    {data && data.rows.length > 0 && <ul className="record-panel record-list">
      {data.rows.map(row => {
        const practice = row.kind === 'practice'
        const legacy = row.kind === undefined
        const beat = row.kind === 'analysis' || row.kind === 'recording' || (legacy && row.screen === 'beat')
        const sound = savedSound(row, data.sounds)
        const Icon = row.kind === 'recording' ? WaveformIcon : beat ? MetronomeIcon : ChartBarIcon
        const href = practice && isRecordId(row.job_id) && isRecordId(row.practice_id) ? `#/records/${row.job_id}/${row.practice_id}`
          : beat && !legacy && isRecordId(row.id) ? `#/records/beat/${row.id}` : undefined
        const open = row.kind === 'recording' ? '녹음 열기' : '결과 보기'
        return <li key={practice ? `${row.job_id}/${row.id}` : row.id} className="record-row">
          <div className="record-row-entry">
            <span className="record-icon" aria-hidden="true"><Icon size={24} weight="duotone" /></span>
            <div>
              <p className="muted"><SavedDate date={row.date} /> · {beat ? '박자 점검' : '연주 점검'}{legacy && ' · 이전 방식'}</p>
              <h2>{row.title}</h2>
              <EntrySummary row={row} />
              {sound && row.kind === 'analysis' && <p className="muted">보관한 소리 있음</p>}
            </div>
          </div>
          <div className="record-row-buttons">
            {href && <a className="btn" href={href} aria-label={`${row.title} ${open}`}>{open}</a>}
            <button className="btn record-quiet" type="button" disabled={Boolean(deleting)} aria-label={`${row.title} ${row.kind === 'recording' ? '녹음' : '기록'} 삭제`} onClick={() => {
              const item = row.kind === 'recording' ? '녹음' : '기록'
              if (window.confirm(`‘${row.title}’의 ${item}을 삭제할까요?${row.kind === 'analysis' && row.recording_id ? ' 보관한 소리도 지워져요.' : ''}`)) {
                title.current?.focus()
                void remove(row)
              }
            }}>{deleting === row ? '삭제 중' : '삭제'}</button>
          </div>
        </li>
      })}
    </ul>}
  </div>
}

function BeatCurve({ report }: { report: BeatRecord['report'] }) {
  const rows = report.curve?.filter(row => Number.isFinite(row.time) && Number.isFinite(row.bpm))
  if (!rows?.length) return null
  const reference = (row: typeof rows[number]) => row.ref ?? report.reference
  const first = rows[0]!.time
  const end = Math.max(rows.at(-1)!.time, first + 1)
  const relative = rows.map(row => {
    const goal = reference(row)
    return { ...row, value: goal && goal > 0 ? (row.bpm / goal - 1) * 100 : null }
  })
  const points = relative.filter((row): row is typeof row & { value: number } => row.value !== null)
  if (points.length === 0) return null
  const limit = Math.max(4, ...points.map(row => Math.abs(row.value)))
  const y = (value: number) => 50 - value * 44 / limit
  const paths = new Map<number, string[]>()
  for (const row of points) {
    const path = paths.get(row.segment) ?? []
    path.push(`${(row.time - first) * 320 / (end - first)},${y(row.value)}`)
    paths.set(row.segment, path)
  }
  return <section className="record-panel record-note">
    <h2>박자 흐름</h2>
    <svg className="record-lane" viewBox="0 0 320 100" preserveAspectRatio="none" role="img" aria-label="시간에 따라 기준보다 빠르거나 늦은 정도">
      <rect className="record-band" y={y(2)} width="320" height={y(-2) - y(2)} />
      <path className="record-axis" d="M0 50H320" />
      {[...paths].map(([segment, path]) => <polyline key={segment} className="record-mark record-late" points={path.join(' ')} />)}
    </svg>
    <p className="muted">초록 띠는 기준의 ±2% 안이에요.</p>
  </section>
}

function BeatResult({ id }: { id: string }) {
  const { data, error, reload } = useHistory()
  const row = data?.rows.find(item => (item.kind === 'recording' || item.kind === 'analysis') && item.id === id)
  const analysis = row?.kind === 'analysis' ? row : undefined
  const sound = row && data && savedSound(row, data.sounds)
  return <div className="records stack">
    <Back />
    <header className="record-note">
      <h1>{row?.title ?? '박자 점검'}</h1>
      {row && <p className="muted"><SavedDate date={row.date} /> · 박자 점검</p>}
    </header>
    {error && <ErrorNotice message={error} retry={reload} />}
    {!row && data && <ErrorNotice message="저장된 박자 점검을 찾을 수 없어요." retry={data.soundsUnavailable ? reload : undefined} />}
    {!data && !error && <p role="status">저장된 박자 점검을 불러오고 있어요.</p>}
    {analysis && <>
      <section className="record-panel record-note" aria-label="박자 점검 결과">
        <div className="record-score"><strong className="num">{number(analysis.bpm_average)}</strong><span>평균 BPM</span></div>
        {analysis.target_bpm != null && <p>목표 {number(analysis.target_bpm)} BPM</p>}
        <ul className="record-issues">
          <li>±2% 안 <b>{Math.round(analysis.keep_ratio * 100)}%</b></li>
          <li>{analysis.even_label} · {number(analysis.even_ms)}ms</li>
          <li>처음과 끝 · {analysis.trend_label}</li>
        </ul>
        {analysis.report.trend && <p>처음 {number(analysis.report.trend.first_bpm)} → 끝 {number(analysis.report.trend.last_bpm)} BPM</p>}
      </section>
      <BeatCurve report={analysis.report} />
      {analysis.spots.length > 0 && <section className="record-panel record-note">
        <h2>흔들린 곳</h2>
        <ul className="record-spots">{analysis.spots.map((spot, index) => <li key={`${index}-${spot}`}>{spot}</li>)}</ul>
      </section>}
    </>}
    {row?.kind === 'recording' && <p className="record-panel">아직 점검 결과가 없는 녹음이에요.</p>}
    {sound && <section className="record-panel record-note">
      <h2>보관한 녹음</h2>
      <audio className="record-audio" aria-label="박자 점검 녹음" controls preload="none" src={recordedSound(sound)} />
      <div className="record-actions"><a className="btn" href={recordedSound(sound)} download>녹음 저장</a>
        <a className="btn" href={`#/tempo?record=${sound}`}>녹음 다시 점검</a></div>
    </section>}
    {data?.soundsUnavailable && <ErrorNotice message="보관한 녹음을 불러오지 못했어요." retry={reload} />}
    <div className="record-actions"><a className="btn record-primary" href="#/tempo">박자 다시 점검</a></div>
  </div>
}

export function Records({ route, recording }: { route: string; recording?: File }) {
  const [tab, first, second, extra] = route.split('/')
  if (tab === 'records' && first && second && !extra && isRecordId(second)) {
    if (first === 'beat') return <BeatResult key={second} id={second} />
    if (isRecordId(first)) return <PracticeResult key={route} job={first} practice={second} recording={recording} />
  }
  if (route === 'records') return <HistoryList />
  return <div className="records stack"><Back /><h1>기록</h1><ErrorNotice message="기록을 찾을 수 없어요." /></div>
}
