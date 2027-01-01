import { StopIcon } from '@phosphor-icons/react'
import { kitState } from '../domain/kit'
import { type Cue, type Frame, type Mode, type Selection } from '../domain/practice'
import { KitPanel } from './KitPanel'
import { Sheet } from './Sheet'

const words: Record<Cue, string> = {
  ready: '준비', listen: '악보 듣는 중', waiting: '소리를 기다려요', ok: '● 잘 맞아요', end: '악보 끝',
  early: '▲ 조금 빨라요', late: '▼ 조금 늦어요', missed: '○ 못 들었어요', lost: '박자 찾는 중',
}

export function PracticeStage({ selection, frame, mode, stop }: { selection: Selection; frame: Frame | null; mode: Mode; stop: () => void }) {
  const { score, part } = selection
  const bar = score.bars[(frame?.bar ?? part.first) - 1]!
  const first = score.bars[part.first - 1]!
  const last = score.bars[part.last - 1]!
  const tick = frame?.tick ?? first.tick
  const target = frame?.target ?? part.bpm
  const state = kitState(score.events, frame && !frame.count ? tick : null, 15 / target, first.tick, last.tick + last.ticks)
  return <section className="performance" aria-label="연습 중">
    <div className="stage-status" data-cue={frame?.cue ?? 'waiting'}>
      <h1>{frame ? words[frame.cue] : mode === 'mic' ? '마이크 연결 중' : '소리 준비 중'}</h1>
      <p className="readout"><strong className="num">{frame?.count || (mode === 'listen' ? Math.round(target) : frame?.bpm ?? '–')}</strong> {frame?.count ? '박 뒤 시작' : 'BPM'}</p>
      <p>{frame?.lap && `${frame.lap}회차 · `}{frame?.cue === 'end' && mode === 'mic' ? (frame.heard ? '연주를 멈추면 저절로 끝나요' : '녹음 중 · 끝내기를 눌러 주세요') : `목표 ${Math.round(target)} BPM · ${bar.number} / ${part.last}마디`}</p>
      <svg className="timing-line" viewBox="0 0 300 44" aria-label="박자 줄, 위는 빠름 아래는 늦음" role="img">
        <path d="M0 22H300" stroke="currentColor" opacity=".5" />
        {frame?.offsets.map((v, i, list) => <circle key={i} cx={293 - (list.length - i - 1) * 12} cy={22 + Math.min(18, Math.max(-18, v / 4))} r="3.4" fill="currentColor" />)}
      </svg>
    </div>
    <div className="stage-sheet"><Sheet score={score} part={part} bar={bar.number} tick={tick} loop={Boolean(frame?.lap)} /></div>
    <div className="stage-chart"><KitPanel playing state={state} events={score.events} /></div>
    <div className="stage-end">
      <span>{mode === 'listen' ? score.title : '실시간 참고용 · 정밀 점검은 종료 후'}</span>
      <button type="button" className="btn primary" onClick={stop}><StopIcon weight="fill" aria-hidden="true" />{frame ? '끝내기' : '취소'}</button>
    </div>
  </section>
}
