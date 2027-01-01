import { memo, useMemo } from 'react'
import { NAMES, type Hit, type Instrument } from '../domain/kit'
import type { Bar, Score, Part } from '../domain/practice'
import { beatsOf, LINE, sheetAt, type Onset } from '../domain/staff'
import { useMedia } from './hooks/media'

const W = 300
const TOP = 12
const y = (name: string) => 42 + LINE[name as Instrument] * 5
const crossed = (name: string) => /hat|crash|ride|china|splash|stick/.test(name)

function Head({ hit, x }: { hit: Hit; x: number }) {
  return <g transform={`translate(${x} ${y(hit.instrument)})`}>
    <title>{NAMES[hit.instrument as Instrument]}</title>
    {LINE[hit.instrument as Instrument] <= -2 && <path className="ledger" d="M-8 0h16" />}
    {crossed(hit.instrument) ? <path d="M-4 -4l8 8m0-8-8 8" className="cross" /> : <ellipse rx="5.4" ry="3.9" transform="rotate(-20)" />}
    {hit.ghost && <path className="thin" d="M-8 -5q-3 5 0 10M8 -5q3 5 0 10" />}
    {hit.instrument === 'open_hat' && <circle className="thin" cx="-8" cy="-7" r="2.6" />}
  </g>
}

/** 꼬리가 있는 이웃끼리 묶는다. 혼자면 꼬리를 그린다. */
function Beams({ onsets, x }: { onsets: Onset[]; x: (at: number) => number }) {
  const stem = (onset: Onset) => x(onset.at) + 4.6
  return <>{onsets.flatMap((onset, i) => {
    const before = onsets[i - 1]?.beams ?? 0
    const next = onsets[i + 1]
    return Array.from({ length: onset.beams }, (_, level) => {
      const line = TOP + level * 6
      if (!before && !next?.beams) return <path key={`${i}:${level}`} className="flag" d={`M${stem(onset)} ${line}q1 6 7 9`} />
      if (next && next.beams > level) return <path key={`${i}:${level}`} className="beam" d={`M${stem(onset) - 0.7} ${line}H${stem(next) + 0.7}`} />
      return before > level ? null : <path key={`${i}:${level}`} className="beam" d={`M${stem(onset)} ${line}h${next?.beams ? 6 : -6}`} />
    })
  })}</>
}

const RESTS: Record<number, string> = { 4: 'M-3 -11l6 7-5 5 6 7q-8-2-5 5', 2: 'M-4 -5q1 4 7 0l-4 13', 1: 'M-3 -7q1 4 7 0l-5 18M-5 0q1 4 7 0', 0.5: 'M-2 -12q1 4 7 0l-6 23M-4 -5q1 4 7 0M-6 2q1 4 7 0' }

const Measure = memo(function Measure({ bar, events }: { bar: Bar; events: readonly Hit[] }) {
  const beats = useMemo(() => beatsOf(bar, events), [bar, events])
  const x = (at: number) => 20 + ((at - bar.tick) / bar.ticks) * (W - 30)
  return <g className="ink">
    <path className="lines" d={[0, 1, 2, 3, 4].map((i) => `M0 ${42 + i * 10}h${W}`).join('')} />
    <path className="barline" d={`M${W} 42v40`} />
    <text className="bar-number" x="2" y="27">{bar.number}</text>
    {beats.every((beat) => !beat.onsets.length) ? <rect x={W / 2 - 8} y="52" width="16" height="5" /> : beats.map((beat, index) => <g key={index}>
      {beat.rests.map((rest) => <g key={rest.at} transform={`translate(${x(rest.at)} 62)`}><path className="rest" d={RESTS[rest.ticks]} />{rest.dot && <circle cx="9" cy="-5" r="1.6" />}</g>)}
      {beat.onsets.map((onset) => <g key={onset.at}>
        <path className="stem" d={`M${x(onset.at) + 4.6} ${Math.max(...onset.hits.map((hit) => y(hit.instrument)))}V${TOP}`} />
        {onset.hits.map((hit, i) => <Head key={i} hit={hit} x={x(onset.at)} />)}
        {onset.dot && <circle cx={x(onset.at) + 10} cy="57" r="1.6" />}
        {onset.hits.some((hit) => hit.accent) && <path className="thin" d={`M${x(onset.at) - 3} 1l8 3-8 3`} />}
      </g>)}
      <Beams onsets={beat.onsets} x={x} />
      {beat.tuplet && <text className="tuplet" x={x(bar.tick + index * bar.beat + bar.beat / 3) + 4.6} y="8">{beat.tuplet}</text>}
    </g>)}
  </g>
})

/** 지금 마디와 다음 마디들. 칠 때 눈이 앞서 읽을 수 있게 한다. */
export function Sheet({ score, part, bar, tick, loop }: { score: Score; part: Part; bar: number; tick: number; loop: boolean }) {
  const wide = useMedia('(min-width: 720px) and (min-height: 541px)')
  const perRow = wide ? 2 : 1
  const rows = sheetAt(part.first, part.last, bar, perRow, wide ? 3 : 2, loop)
  const now = score.bars[bar - 1]!
  return <div className="sheet" role="img" aria-label={`${bar}마디 악보와 다음 마디`}>
    {rows.map((numbers, slot) => <svg key={slot} viewBox={`0 0 ${W * perRow} 102`} aria-hidden="true">
      {numbers.map((number, column) => <g key={number} transform={`translate(${column * W} 0)`}>
        {number === bar && <><rect className="now-bar" x="1" y="0" width={W - 2} height="101" rx="10" /><rect className="playhead" x={20 + ((tick - now.tick) / now.ticks) * (W - 30) - 7} y="6" width="14" height="92" rx="5" /></>}
        <Measure bar={score.bars[number - 1]!} events={score.events} />
      </g>)}
    </svg>)}
  </div>
}
