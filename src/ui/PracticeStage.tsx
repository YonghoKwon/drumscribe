import { useMemo } from 'react'
import { StopIcon } from '@phosphor-icons/react'
import { kitState, NAMES, type Hit, type Instrument } from '../domain/kit'
import { atTick, type Bar, type Cue, type Frame, type Mode, type Selection } from '../domain/practice'
import { KitPanel } from './KitPanel'

const line: Record<Instrument, number> = {
  kick: 7, snare: 3, side_stick: 3, high_tom: 1, mid_tom: 2, floor_tom: 5, closed_hat: -1,
  pedal_hat: 9, open_hat: -1, ride: 0, ride_bell: 0, crash: -2, china: -2, splash: -2,
}
const words: Record<Cue, string> = {
  ready: '준비', listen: '악보 듣는 중', waiting: '소리를 기다려요', ok: '● 잘 맞아요', end: '악보 끝',
  early: '▲ 조금 빨라요', late: '▼ 조금 늦어요', missed: '○ 못 들었어요', lost: '박자 찾는 중',
}

function Staff({ bar, events, tick }: { bar: Bar; events: readonly Hit[]; tick: number }) {
  const x = (at: number) => 18 + (at - bar.tick) / bar.ticks * 416
  const notes = useMemo(() => events.filter(hit => atTick(hit) >= bar.tick && atTick(hit) < bar.tick + bar.ticks), [bar, events])
  return <svg className="staff" viewBox="0 0 448 100" role="img" aria-label={`${bar.number}마디 리듬 악보`}>
    {[0, 1, 2, 3, 4].map(i => <path key={i} stroke="currentColor" opacity=".48" d={`M8 ${30 + i * 10}h432`} />)}
    <path stroke="currentColor" strokeWidth="2" d="M8 30v40M440 30v40" />
    {Array.from({ length: Math.ceil(bar.ticks / 4) }, (_, beat) => <text key={beat} x={16 + beat * 4 / bar.ticks * 416} y={96} fill="currentColor" fontSize="12">{beat + 1}</text>)}
    <rect x={x(tick) - 8} y="5" width="16" height="80" rx="5" fill="var(--lit)" />
    {notes.map((hit, index) => {
      const instrument = hit.instrument as Instrument
      const down = instrument === 'kick' || instrument === 'pedal_hat'
      const cross = /hat|crash|ride|china|splash|stick/.test(instrument)
      const active = Math.abs(atTick(hit) - tick) < 0.28
      return <g key={index} transform={`translate(${x(atTick(hit))} ${30 + line[instrument] * 5})`} color={active ? 'var(--kit-ink)' : 'currentColor'}>
        <title>{NAMES[instrument]}</title>
        <path d={down ? 'M-4 0v18' : 'M4 0V-18'} stroke="currentColor" strokeWidth="1.6" />
        {cross ? <path d="M-4 -4l8 8m0-8-8 8" stroke="currentColor" strokeWidth="2.4" /> :
          <ellipse rx="5.5" ry="3.9" transform="rotate(-20)" fill="currentColor" />}
        {hit.ghost && <path d="M-7 -5q-4 5 0 10M7 -5q4 5 0 10" fill="none" stroke="currentColor" />}
        {instrument === 'open_hat' && <circle cy="-10" r="3" fill="none" stroke="currentColor" />}
      </g>
    })}
    {!notes.length && <text x="224" y="54" fill="currentColor" textAnchor="middle">쉼</text>}
  </svg>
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
      <p>{frame?.lap && `${frame.lap}회차 · `}{frame?.cue === 'end' && mode === 'mic' ? '녹음 중 · 끝내기를 눌러 주세요' : `목표 ${Math.round(target)} BPM · ${bar.number} / ${part.last}마디`}</p>
      <svg className="timing-line" viewBox="0 0 300 44" aria-label="박자 줄, 위는 빠름 아래는 늦음" role="img">
        <path d="M0 22H300" stroke="currentColor" opacity=".5" />
        {frame?.offsets.map((v, i, list) => <circle key={i} cx={293 - (list.length - i - 1) * 12} cy={22 + Math.min(18, Math.max(-18, v / 4))} r="3.4" fill="currentColor" />)}
      </svg>
    </div>
    <div className="stage-chart">
      <Staff bar={bar} events={score.events} tick={tick} />
      <KitPanel playing state={state} events={score.events} />
    </div>
    <div className="stage-end">
      <span>{mode === 'listen' ? score.title : '실시간 참고용 · 정밀 점검은 종료 후'}</span>
      <button type="button" className="btn primary" onClick={stop}><StopIcon weight="fill" aria-hidden="true" />{frame ? '끝내기' : '취소'}</button>
    </div>
  </section>
}
