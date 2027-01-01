import { useState, type FormEvent } from 'react'
import { CaretLeftIcon, CaretRightIcon, PencilSimpleIcon, PlayIcon } from '@phosphor-icons/react'
import { confirmPdf, editPdf, pdfAsset, pdfScore, practiceUrl, scoreId, type PdfBar, type PdfHit, type PdfScore, type ScoreRow } from '../data/scores'
import { INSTRUMENTS, NAMES, type Instrument } from '../domain/kit'
import { ScoreNotation, ScorePages } from '../ui/ScoreNotation'
import { useScoreAction, useScoreLeaveGuard, useScoreRead } from '../ui/hooks/scores'

const editableHit = ({ instrument, tick, ghost, accent, flam, duration_quarters, tremolo_slashes }: PdfHit): PdfHit => ({
  instrument, tick, ghost, accent, flam, duration_quarters, tremolo_slashes,
})
const fraction = (value: string) => { const [top, bottom = 1] = value.split('/').map(Number); return (top ?? 0) / bottom }

function PdfOriginal({ id, data, bar }: { id: string; data: PdfScore; bar: PdfBar }) {
  const page = data.score.pages?.find(page => page.page === bar.page)
  const [x, y, right, bottom] = bar.source_rect ?? []
  const valid = x !== undefined && y !== undefined && right !== undefined && bottom !== undefined && right > x && bottom > y
  return <section className="score-notation" aria-label="PDF 원본">
    <h3>PDF 원본</h3>
    {page && valid && <svg className="score-paper score-crop" viewBox={`${x} ${y} ${right - x} ${bottom - y}`} role="img" aria-label={`${bar.number}마디 PDF 원본, ${page.page}쪽`}>
      <image href={pdfAsset(id, `page-${page.page}.png`)} width={page.width} height={page.height} />
    </svg>}
    <a className="score-link" href={pdfAsset(id, 'source.pdf')} target="_blank" rel="noreferrer">PDF 원본 전체 열기</a>
  </section>
}

function PdfEditor({ id, data, bar, onBar, onClose, onSave, onReload }: {
  id: string; data: PdfScore; bar: PdfBar; onBar: (number: number) => void; onClose: () => void; onSave: (revision: number) => void; onReload: () => void
}) {
  const original = bar.hits.map(editableHit)
  const [hits, setHits] = useState(original)
  const [instrument, setInstrument] = useState<Instrument>('closed_hat')
  const [position, setPosition] = useState('0')
  const [signature, setSignature] = useState(bar.time_signature)
  const [bpm, setBpm] = useState(String(data.score.bpm))
  const [hint, setHint] = useState('')
  const action = useScoreAction()
  const hitsChanged = JSON.stringify(hits) !== JSON.stringify(original)
  const dirty = hitsChanged || signature !== bar.time_signature || Number(bpm) !== data.score.bpm
  const canLeave = useScoreLeaveGuard(dirty, action.busy)

  function addHit() {
    const tick = Number(position)
    const limit = bar.pickup_quarters ? fraction(bar.pickup_quarters) * 4 : fraction(signature) * 16
    if (!position || !Number.isFinite(tick) || tick < 0 || tick >= limit) { setHint('마디 길이 안에 있는 위치를 입력해 주세요.'); return }
    if (hits.some(hit => hit.instrument === instrument && hit.tick === tick)) { setHint('그 자리에 같은 악기의 음표가 있어요.'); return }
    const restored = original.filter(hit => hit.instrument === instrument && hit.tick === tick)
    setHits([...hits, ...(restored.length ? restored : [{ instrument, tick }])])
    setHint(`${NAMES[instrument]} ${tick} 위치에 넣었어요. 저장하기를 눌러 주세요.`)
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const submitter = (event.nativeEvent as SubmitEvent).submitter
    const reviewed = submitter instanceof HTMLButtonElement && submitter.value === 'reviewed'
    void action.run(async () => {
      const updated = await editPdf(id, data.state.revision, {
        measure: bar.number, reviewed, hits: hitsChanged ? hits : undefined,
        bpm: Number(bpm) !== data.score.bpm ? Number(bpm) : undefined,
        time_signature: signature !== bar.time_signature ? signature : undefined,
      })
      onSave(updated.revision)
    })
  }

  const { number } = bar
  return <section className="stack score-editor" aria-label="PDF 확인 및 수정">
    <div className="between"><h3>{number}마디 확인</h3><button className="btn" type="button" disabled={action.busy} onClick={() => { if (canLeave()) onClose() }}>악보 전체로</button></div>
    <div className="between" role="group" aria-label="확인할 마디">
      <button className="btn" type="button" disabled={number <= 1 || action.busy} onClick={() => { if (canLeave()) onBar(number - 1) }}><CaretLeftIcon aria-hidden="true" />이전 마디</button>
      <span className="muted">{number} / {data.score.bars.length}마디</span>
      <button className="btn" type="button" disabled={number >= data.score.bars.length || action.busy} onClick={() => { if (canLeave()) onBar(number + 1) }}>다음 마디<CaretRightIcon aria-hidden="true" /></button>
    </div>
    {bar.review.length > 0 && <ul className="score-review" aria-label="확인할 내용">{[...new Set(bar.review.map(review => review.reason))].map(reason => <li key={reason}>{reason}</li>)}</ul>}
    <div className="score-compare">
      <PdfOriginal id={id} data={data} bar={bar} />
      <section className="score-notation" aria-label="읽은 악보"><h3>읽은 악보</h3><ScoreNotation path={`${pdfAsset(id, 'score.musicxml')}?v=${data.state.revision}`} from={number} through={number} label={`${number}마디 읽은 악보`} /></section>
    </div>
    <form className="stack" onSubmit={save}>
      <fieldset className="score-fields" disabled={action.busy}>
        <label>이 마디 박자표<input value={signature} onChange={event => setSignature(event.currentTarget.value)} pattern="(?:[1-9]|1[0-6])/(?:2|4|8|16)" title="예: 4/4 또는 6/8" required /></label>
        <label>악보 기본 BPM<input type="number" value={bpm} min={20} max={400} step="any" onChange={event => setBpm(event.currentTarget.value)} required /></label>
      </fieldset>
      <fieldset className="score-fields" disabled={action.busy}>
        <legend>음표 넣기</legend>
        <div className="score-control"><label htmlFor="pdf-edit-instrument">악기</label><select id="pdf-edit-instrument" value={instrument} onChange={event => setInstrument(event.currentTarget.value as Instrument)}>{INSTRUMENTS.map(name => <option key={name} value={name}>{NAMES[name]}</option>)}</select></div>
        <label>위치 (16분음표 단위)<input type="number" step="any" value={position} onChange={event => setPosition(event.currentTarget.value)} aria-describedby="pdf-position-help" /></label>
        <button className="btn" type="button" onClick={addHit}>음표 넣기</button>
        <p id="pdf-position-help" className="muted score-field-note">마디 시작은 0이고, 한 박(4분음표)은 4예요.</p>
      </fieldset>
      {hint && <p role="status">{hint}</p>}
      {hits.length > 0 && <details><summary>이 마디 음표 {hits.length}개</summary><ul className="score-notes">{hits.map((hit, index) => <li key={`${hit.instrument}:${hit.tick}:${index}`}>
        <span>{NAMES[hit.instrument] ?? hit.instrument} · {hit.tick}{hit.ghost ? ' · 고스트' : ''}{hit.accent ? ' · 악센트' : ''}{hit.flam ? ' · 꾸밈음' : ''}</span>
        <button type="button" className="btn" disabled={action.busy} aria-label={`${NAMES[hit.instrument]} ${hit.tick} 위치 음표 빼기`} onClick={() => setHits(hits.filter((_, at) => at !== index))}>빼기</button>
      </li>)}</ul></details>}
      {dirty && <p role="status">저장하지 않은 수정이 있어요.</p>}
      {action.error && <div className="score-actions"><p role="alert">{action.error} 입력한 수정은 이 화면에 남아 있어요.</p><button className="btn" type="button" onClick={() => { if (canLeave()) onReload() }}>최신 악보 불러오기</button></div>}
      <div className="score-actions">
        {dirty && <button type="submit" className="btn score-primary" disabled={action.busy}>{action.busy ? '저장 중' : '저장하기'}</button>}
        {bar.review.length > 0 && <button type="submit" className="btn" value="reviewed" disabled={action.busy}>{dirty ? '저장하고 확인 표시 지우기' : '이 마디 확인 완료'}</button>}
      </div>
    </form>
  </section>
}

export function ScorePdf({ row, refresh }: { row: ScoreRow; refresh: () => void }) {
  const [revision, setRevision] = useState<number>()
  const [selected, setSelected] = useState<number>()
  const [saved, setSaved] = useState(false)
  const [confirmed, setConfirmed] = useState<string>()
  const action = useScoreAction()
  useScoreLeaveGuard(false, action.busy)
  const { value: data, error, reload } = useScoreRead(pdfScore, row.id, revision)
  if (error) return <div className="stack"><p role="alert">{error}</p><button className="btn" type="button" onClick={reload}>PDF 악보 다시 불러오기</button></div>
  if (!data) return <p role="status">PDF 악보를 불러오고 있어요.</p>
  const { bars, questions } = data.score
  const review = bars.filter(bar => bar.review.length)
  const unanswered = questions?.filter(question => !question.answer).length ?? 0
  const current = selected && bars[Math.min(selected, bars.length) - 1]
  const job = confirmed ?? (data.state.confirmed ? data.state.practice_job_id : undefined)
  const prior = data.state.practice_job_id

  function save(next: number) {
    setRevision(next)
    setSaved(true)
    setConfirmed(undefined)
    refresh()
  }

  function confirmScore() {
    if (!data) return
    if ((review.length || unanswered) && !confirm('확인이 남아 있어요. 지금 읽힌 내용으로 악보를 확정할까요?')) return
    void action.run(async () => {
      const next = await confirmPdf(row.id, data.state.revision)
      if (!scoreId(next.practice_job_id)) throw new Error('연습용 악보를 찾을 수 없어요.')
      setConfirmed(next.practice_job_id)
      refresh()
    })
  }

  return <div className="stack">
    {saved && <p role="status">수정한 악보를 저장했어요.</p>}
    {current ? <PdfEditor key={`${data.state.revision}:${current.number}`} id={row.id} data={data} bar={current} onBar={setSelected} onClose={() => setSelected(undefined)} onSave={save} onReload={reload} /> : <>
      {(review.length > 0 || unanswered > 0) && <p>{[review.length ? `확인할 마디 ${review.length}개` : '', unanswered ? `악기 질문 ${unanswered}개` : ''].filter(Boolean).join(' · ')}</p>}
      <div className="score-actions">
        {scoreId(job) ? <a className="btn score-primary" href={practiceUrl(job)}><PlayIcon weight="fill" aria-hidden="true" />연습하기</a>
          : <button className="btn score-primary" type="button" disabled={action.busy || !bars.length} onClick={confirmScore}>{action.busy ? '확정 중' : '악보 확정하기'}</button>}
        <button type="button" className="btn" onClick={() => setSelected(review[0]?.number ?? 1)} disabled={action.busy || !bars.length}><PencilSimpleIcon aria-hidden="true" />PDF 확인하고 수정하기</button>
      </div>
      {!job && scoreId(prior) && <a className="score-link" href={practiceUrl(prior)}>마지막 확정본으로 연습하기</a>}
      {action.error && <div className="score-actions"><p role="alert">{action.error}</p><button className="btn" type="button" onClick={reload}>최신 악보 불러오기</button></div>}
      <ScorePages path={`${pdfAsset(row.id, 'score.musicxml')}?v=${data.state.revision}`} count={bars.length} title={data.state.title} />
    </>}
    <a className="score-link" href={`/scores.html?score=${row.id}${current ? `&bar=${current.number}` : ''}`}>기존 PDF 편집 도구 열기</a>
  </div>
}
