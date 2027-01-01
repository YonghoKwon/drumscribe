import { useState } from 'react'
import { CaretLeftIcon, CaretRightIcon } from '@phosphor-icons/react'
import { useScoreNotation } from './hooks/score-notation'

export function ScoreNotation({ path, from, through, label, hideGeneratedLegend = false }: { path: string; from: number; through: number; label: string; hideGeneratedLegend?: boolean }) {
  const { holder, ready, error, retry } = useScoreNotation(path, from, through, hideGeneratedLegend)
  return <div className="score-notation">
    <div className="score-paper" role="img" aria-label={label} aria-busy={!ready && !error}><div ref={holder} aria-hidden="true" /></div>
    {error ? <div className="score-actions"><p role="alert">{error}</p><button className="btn" type="button" onClick={retry}>악보 그림 다시 불러오기</button></div>
      : !ready && <p className="muted" role="status">악보를 그리고 있어요.</p>}
  </div>
}

const pageSize = 12

export function ScorePages({ path, count, title, hideGeneratedLegend }: { path: string; count: number; title: string; hideGeneratedLegend?: boolean }) {
  const [page, setPage] = useState(0)
  const total = Math.max(1, Math.ceil(count / pageSize))
  const current = Math.min(page, total - 1)
  const from = current * pageSize + 1
  const through = Math.min(count, from + pageSize - 1)
  return <div className="score-notation">
    <ScoreNotation path={path} from={from} through={count ? through : 10000} label={`${title} 드럼 악보${count ? `, ${from}~${through}마디` : ''}`} hideGeneratedLegend={hideGeneratedLegend} />
    {total > 1 && <div className="between" role="group" aria-label="악보 마디 넘기기">
      <button className="btn" type="button" aria-label="이전 마디 묶음" onClick={() => setPage(current - 1)} disabled={current === 0}><CaretLeftIcon aria-hidden="true" />이전</button>
      <span className="muted" role="status">{from}–{through} / {count}마디</span>
      <button className="btn" type="button" aria-label="다음 마디 묶음" onClick={() => setPage(current + 1)} disabled={current + 1 >= total}>다음<CaretRightIcon aria-hidden="true" /></button>
    </div>}
  </div>
}
