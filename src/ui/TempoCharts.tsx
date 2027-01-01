import { chart, clockText } from '../../frontend/beat-report.mjs'
import { TEMPO_WINDOW, type TempoFrame, type TempoReport } from '../domain/tempo'

const width = 360
const height = 210
const left = 38
const right = width - 8

export function RecentTempoChart({ frame }: { frame: TempoFrame }) {
  const { trace, elapsed, reference } = frame
  const centre = reference ?? trace.at(-1)?.bpm
  if (!centre) return <div className="tempo-chart tempo-chart-empty">타격을 감지하면 BPM 흐름이 여기 표시돼요.</div>
  const reach = Math.min(centre * 0.15, Math.max(centre * 0.08, ...trace.map(point => Math.abs(point.bpm - centre) * 1.1)))
  const y = (bpm: number) => height / 2 - Math.max(-reach, Math.min(reach, bpm - centre)) / reach * (height / 2 - 20)
  const x = (time: number) => left + (1 - (elapsed - time) / TEMPO_WINDOW) * (right - left)
  const path = trace.map((point, i) => {
    const previous = trace[i - 1]
    const command = previous && point.time - previous.time <= 0.5 ? 'L' : 'M'
    return `${command}${x(point.time).toFixed(1)} ${y(point.bpm).toFixed(1)}`
  }).join(' ')
  const ticks = [centre * 1.05, centre, centre * 0.95]
  return (
    <svg className="tempo-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="최근 30초 BPM 흐름">
      {reference !== null && <rect className="tempo-band" x={left} width={right - left} y={y(reference * 1.02)} height={y(reference * 0.98) - y(reference * 1.02)} />}
      {ticks.map(bpm => <g key={bpm}>
        <line className="tempo-gridline" x1={left} x2={right} y1={y(bpm)} y2={y(bpm)} />
        <text x={4} y={y(bpm) + 4}>{Math.round(bpm)}</text>
      </g>)}
      <text x={left} y={height - 3}>30초 전</text>
      <text x={right} y={height - 3} textAnchor="end">지금</text>
      <path className="tempo-curve" d={path} />
      {trace.at(-1) && !frame.resting && <circle className="tempo-marker" cx={x(trace.at(-1)!.time)} cy={y(trace.at(-1)!.bpm)} r={3} />}
    </svg>
  )
}

export function TempoResultChart({ report }: { report: TempoReport }) {
  if (!report.curve.length) return null
  const graph = chart(report, width, height)
  return (
    <svg className="tempo-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="분석한 전체 BPM 흐름과 기준 2% 범위">
      {graph.ticks.map(tick => <g key={tick.bpm}>
        <line className="tempo-gridline" x1={left} x2={right} y1={tick.y} y2={tick.y} />
        <text x={4} y={tick.y + 4}>{tick.bpm}</text>
      </g>)}
      {graph.bands.map((points, i) => <polygon className="tempo-band" points={points} key={i} />)}
      {graph.spots.map((spot, i) => <rect className="tempo-spot" data-direction={spot.direction} key={i} x={spot.x} width={spot.width} y={graph.top} height={height - graph.top - graph.bottom} />)}
      {graph.lines.map((points, i) => <polyline className="tempo-curve" points={points} key={i} />)}
      <text x={left} y={height - 3}>{clockText(graph.begin)}</text>
      <text x={right} y={height - 3} textAnchor="end">{clockText(graph.end)}</text>
    </svg>
  )
}
