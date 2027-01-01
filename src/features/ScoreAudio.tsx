import { useState, type FormEvent } from 'react'
import { PlayIcon } from '@phosphor-icons/react'
import { audioScore, editAudio, practiceUrl, scoreId, scoreUrl, type AudioScore } from '../data/scores'
import { ScorePages } from '../ui/ScoreNotation'
import { useScoreAction, useScoreLeaveGuard, useScoreRead } from '../ui/hooks/scores'

function AudioEditor({ job, updated, reload }: { job: AudioScore; updated: (job: AudioScore) => void; reload: () => void }) {
  const [bpm, setBpm] = useState(String(job.bpm))
  const [first, setFirst] = useState(String(job.first_beat))
  const start = job.notation_start ?? job.notation_window?.start ?? 0
  const [position, setPosition] = useState(String(start))
  const action = useScoreAction()
  const dirty = Number(bpm) !== job.bpm || Number(first) !== job.first_beat || Number(position) !== start
  const canLeave = useScoreLeaveGuard(dirty, action.busy)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!dirty) return
    void action.run(async () => {
      const next = await editAudio(job, { bpm: Number(bpm), first_beat: Number(first), notation_start: Number(position) === start ? undefined : Number(position) })
      updated(next)
    })
  }

  return <details>
    <summary>채보 박자와 시작 위치 수정</summary>
    <form className="stack" onSubmit={submit}>
      <fieldset className="score-fields" disabled={action.busy}>
        <label>BPM<input type="number" min="20" max="400" step="any" required value={bpm} onChange={event => setBpm(event.currentTarget.value)} /></label>
        <label>첫 박 위치 (초)<input type="number" min="0" max={job.duration} step="any" required value={first} onChange={event => setFirst(event.currentTarget.value)} /></label>
        <label>악보 시작 위치 (초)<input type="number" min="0" max={job.notation_window?.end ?? job.duration} step="any" required value={position} onChange={event => setPosition(event.currentTarget.value)} /></label>
      </fieldset>
      {dirty && <p role="status">저장하지 않은 수정이 있어요.</p>}
      {action.error && <p role="alert">{action.error} 입력한 수정은 이 화면에 남아 있어요.</p>}
      <div className="score-actions">
        <button type="submit" className="btn score-primary" disabled={!dirty || action.busy}>{action.busy ? '다시 그리는 중' : '저장하고 다시 그리기'}</button>
        {action.error && <button type="button" className="btn" onClick={() => { if (canLeave()) reload() }}>최신 악보 불러오기</button>}
      </div>
    </form>
  </details>
}

export function ScoreAudio({ id, title, refresh }: { id: string; title?: string; refresh: () => void }) {
  const [saved, setSaved] = useState<AudioScore>()
  const read = useScoreRead(audioScore, id)
  const job = saved ?? read.value
  const name = title ?? job?.title ?? '연습 악보'
  if (read.error) return <div className="stack"><p role="alert">{read.error}</p><button className="btn" type="button" onClick={read.reload}>악보 다시 불러오기</button></div>
  if (!job) return <p role="status">악보를 불러오고 있어요.</p>
  if (job.status !== 'done') return <p role="status">아직 열 수 없는 채보 결과예요. 악보 목록에서 진행 상태를 확인해 주세요.</p>
  const snapshot = job.source_type === 'pdf' || scoreId(job.score_id)
  return <div className="stack">
    {!title && <h2>{name}</h2>}
    {snapshot && <p className="muted">PDF 확정본{job.score_revision ? ` · 버전 ${job.score_revision}` : ''}</p>}
    <div className="score-actions">
      <a className="btn score-primary" href={practiceUrl(id)}><PlayIcon weight="fill" aria-hidden="true" />연습하기</a>
      {scoreId(job.score_id) && <a className="btn" href={scoreUrl(job.score_id)}>PDF 원본과 편집 열기</a>}
    </div>
    {saved && <p role="status">바꾼 박자로 악보를 저장했어요.</p>}
    <ScorePages path={`/api/jobs/${id}/score.musicxml?v=${job.revision ?? job.score_revision ?? 0}`} count={job.measure_count ?? 0} title={name} hideGeneratedLegend={!snapshot} />
    {!snapshot && <>
      <AudioEditor key={job.revision} job={job} updated={next => { setSaved(next); refresh() }} reload={() => { setSaved(undefined); read.reload() }} />
      <a className="score-link" href={`/index.html?job=${id}`}>기존 채보 화면에서 듣기</a>
    </>}
  </div>
}
