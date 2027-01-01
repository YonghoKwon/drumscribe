import { useState, type FormEvent } from 'react'
import { CaretLeftIcon, CaretRightIcon, FilePdfIcon, MusicNotesIcon, PlusIcon, WaveformIcon } from '@phosphor-icons/react'
import { pendingScore, rememberPendingScore, retryScore, scoreId, scoreUrl, uploadScore, type ScoreKind, type ScoreRow } from '../data/scores'
import { useFeaturedScore, useScoreAction, useScoreLeaveGuard, useScoreLibrary, useScoreRedirect } from '../ui/hooks/scores'
import { ScoreAudio } from './ScoreAudio'
import { ScorePdf } from './ScorePdf'
import '../styles/scores.css'

const names = { pdf: 'PDF 악보', audio: '녹음·음원' }
const formatDate = new Intl.DateTimeFormat('ko-KR', { month: 'short', day: 'numeric' })

function status(row: ScoreRow) {
  if (row.status === 'reading') return row.kind === 'pdf' ? '읽는 중' : '만드는 중'
  if (row.status === 'failed') return '처리 실패'
  if (row.status === 'changed') return '다시 확정 필요'
  if (row.status === 'review') return row.review_count ? `${row.review_count}마디 확인` : '악기 확인'
  return row.job_id ? '연습 가능' : '확정 필요'
}

function meta(row: ScoreRow) {
  return [row.kind === 'pdf' ? 'PDF' : '채보', row.measure_count ? `${row.measure_count}마디` : '', row.bpm ? `${Number(row.bpm.toFixed(1))} BPM` : ''].filter(Boolean).join(' · ')
}

function latestPractice(row: ScoreRow) {
  if (!row.last_practice) return ''
  const date = new Date(row.last_practice.date)
  if (!Number.isFinite(date.getTime())) return ''
  const result = row.last_practice.ok_ratio
  return `${formatDate.format(date)} 연습${result == null ? '' : ` · ${Math.floor(result * 100 + 1e-9)}% 맞음`}`
}

function ScoreProgress({ row }: { row: ScoreRow }) {
  return <div className="score-progress">
    <p>{row.kind === 'pdf' ? 'PDF에서 악보를 읽고 있어요.' : '음원에서 악보를 만들고 있어요.'}</p>
    <progress value={typeof row.progress === 'number' ? row.progress : undefined} max={100} aria-label={`${row.title} 작업 진행률`} />
    <p className="muted">화면을 닫아도 PC에서 작업을 계속해요.</p>
  </div>
}

function ScoreFailed({ row, reload }: { row: ScoreRow; reload: () => void }) {
  const action = useScoreAction()
  const reason = row.error && /[가-힣]/.test(row.error) ? row.error : `${row.kind === 'pdf' ? 'PDF를 읽지' : '악보를 만들지'} 못했어요.`
  return <div className="stack">
    <p role="status">{reason}</p>
    {action.error && <p role="alert">{action.error}</p>}
    <div className="score-actions">
      {row.retry && <button type="button" className="btn" disabled={action.busy} onClick={() => void action.run(async () => { await retryScore(row); reload() })}>{action.busy ? '다시 접수 중' : '같은 파일로 다시 시도'}</button>}
      <a className="btn" href="#/scores/add">다른 파일 고르기</a>
    </div>
  </div>
}

function ScoreList({ rows, selected }: { rows: ScoreRow[]; selected?: string }) {
  const [search, setSearch] = useState('')
  const query = rows.length >= 10 ? search.trim().normalize('NFC').toLocaleLowerCase('ko') : ''
  const shown = rows.filter(row => row.title.normalize('NFC').toLocaleLowerCase('ko').includes(query))
  return <div className="score-list">
    {rows.length >= 10 && <label className="score-filter">악보 검색<input type="search" value={search} onChange={event => setSearch(event.currentTarget.value)} /></label>}
    {!shown.length && <p role="status" className="score-empty">{rows.length ? '검색 결과가 없어요.' : 'PDF 악보나 음원 파일을 더해 보세요.'}</p>}
    {shown.length > 0 && <ul aria-label="내 악보">
      {shown.map(row => <li key={row.id}>
        <a href={scoreUrl(row.id)} aria-current={row.id === selected ? 'true' : undefined}>
          <span className="score-row-icon" aria-hidden="true">{row.kind === 'pdf' ? <FilePdfIcon size={23} weight="duotone" /> : <MusicNotesIcon size={23} weight="duotone" />}</span>
          <span className="score-row-title"><strong>{row.title}</strong><span className="muted">{meta(row)}</span></span>
          <span className="score-tag" data-status={row.status}>{status(row)}</span>
          <CaretRightIcon className="score-chevron" size={18} aria-hidden="true" />
        </a>
        {row.status === 'reading' && row.id !== selected && <ScoreProgress row={row} />}
      </li>)}
    </ul>}
  </div>
}

function ScoreUpload({ accepted }: { accepted: () => void }) {
  const [kind, setKind] = useState<ScoreKind>('pdf')
  const [mode, setMode] = useState<'band' | 'drums'>('band')
  const [file, setFile] = useState<File>()
  const [destination, setDestination] = useState<string>()
  const action = useScoreAction()
  useScoreLeaveGuard(false, action.busy)
  useScoreRedirect(destination)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) return
    void action.run(async () => {
      const id = await uploadScore(kind, file, mode)
      rememberPendingScore(id)
      accepted()
      setDestination(scoreUrl(id))
    })
  }

  return <div className="stack score-add">
    <a className="score-link score-back" href="#/scores"><CaretLeftIcon aria-hidden="true" />악보 목록</a>
    <h1>악보 더하기</h1>
    <form className="score-card stack" onSubmit={submit}>
      <fieldset className="score-source" disabled={action.busy || Boolean(destination)}>
        <legend>어떤 파일인가요?</legend>
        {(Object.keys(names) as ScoreKind[]).map(option => <button key={option} type="button" className="btn" aria-pressed={kind === option} onClick={() => { if (kind !== option) { setKind(option); setFile(undefined) } }}>
          {option === 'pdf' ? <FilePdfIcon size={22} aria-hidden="true" /> : <WaveformIcon size={22} aria-hidden="true" />}{names[option]}
        </button>)}
      </fieldset>
      <fieldset className="score-fields score-upload" disabled={action.busy || Boolean(destination)}>
        <label>{kind === 'pdf' ? 'PDF 파일' : '음원 파일'}<input key={kind} type="file" accept={kind === 'pdf' ? '.pdf,application/pdf' : '.wav,.mp3,.m4a,.mp4,.flac,.ogg,.aac,.webm'} aria-describedby="score-upload-hint" required onChange={event => setFile(event.currentTarget.files?.[0])} /></label>
        <p className="muted score-field-note" id="score-upload-hint">{kind === 'pdf' ? 'PDF 20MB, 30쪽까지' : 'WAV, MP3, M4A, MP4, FLAC, OGG, AAC, WebM · 128MB까지'}</p>
        {kind === 'audio' && <label>음원에 들어 있는 소리<select value={mode} onChange={event => setMode(event.currentTarget.value as 'band' | 'drums')}><option value="band">드럼과 다른 악기</option><option value="drums">드럼만</option></select></label>}
      </fieldset>
      {action.error && <p role="alert">{action.error}</p>}
      <div className="score-actions"><button className="btn score-primary" type="submit" disabled={action.busy || Boolean(destination)}>{action.busy ? 'PC로 보내는 중' : kind === 'pdf' ? 'PDF 올리기' : '음원으로 악보 만들기'}</button></div>
    </form>
    {kind === 'audio' && <a className="score-link" href="/index.html">기존 채보 화면에서 직접 녹음하기</a>}
  </div>
}

export function Scores({ route }: { route: string }) {
  const library = useScoreLibrary()
  const featured = useFeaturedScore(library.rows)
  if (route === 'scores/add') return <ScoreUpload accepted={library.reload} />
  const requested = route === 'scores' ? undefined : route.slice('scores/'.length)
  const row = requested ? library.rows?.find(row => row.id === requested) : featured
  const pending = requested && pendingScore() === requested
  const opening = requested && !row && (pending || !library.rows && !library.notice)
  return <div className="stack score-library" data-detail={Boolean(requested)}>
    <div className="between score-heading">
      <h1>악보</h1>
      <a className="btn score-primary" href="#/scores/add"><PlusIcon size={20} weight="bold" aria-hidden="true" />악보 더하기</a>
    </div>
    {requested && <a className="score-link score-back" href="#/scores"><CaretLeftIcon aria-hidden="true" />악보 목록</a>}
    {library.notice && <div className="score-actions"><p role="alert">{library.notice}</p><button type="button" className="btn" onClick={library.reload}>목록 새로고침</button></div>}
    <div className="score-layout">
      {!library.rows && !library.notice && !requested && <p role="status">악보 목록을 불러오고 있어요.</p>}
      {library.rows && <div className="score-sidebar"><ScoreList rows={library.rows} selected={row?.id} /><a className="score-link" href="/scores.html">이름·버전 관리 및 삭제</a></div>}
      {row && <article key={row.id} className="score-card stack">
        <div><h2>{row.title}</h2><p className="muted">{meta(row)}</p>{latestPractice(row) && <p className="muted">{latestPractice(row)}</p>}</div>
        {row.status === 'reading' ? <ScoreProgress row={row} /> : row.status === 'failed' ? <ScoreFailed row={row} reload={library.reload} />
          : row.kind === 'pdf' ? <ScorePdf row={row} refresh={library.reload} /> : <ScoreAudio id={row.id} title={row.title} refresh={library.reload} />}
      </article>}
      {opening ? <p className="score-card" role="status">{pending ? 'PC에서 작업을 시작하고 있어요.' : '악보를 불러오고 있어요.'}</p>
        : requested && !row && <article className="score-card stack">{scoreId(requested)
          ? <ScoreAudio key={requested} id={requested} refresh={library.reload} /> : <p role="status">악보 주소를 확인해 주세요.</p>}</article>}
    </div>
  </div>
}
