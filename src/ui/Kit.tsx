import { memo, useId, useMemo, type CSSProperties } from 'react'
import { NAMES, type Extras, type Hat, type Instrument, type KitState, type Lit } from '../domain/kit'

type Spot = { cx: number; cy: number; rx: number; ry: number }
type LampProps = Spot & { name: Instrument; level: number; strength: Lit['strength'] | undefined; next: boolean }

/** 고스트는 가운데만, 보통은 전체, 악센트는 바깥 고리까지 켜진다. 색을 못 가려도 세기가 보인다. */
const Lamp = memo(function Lamp({ name, cx, cy, rx, ry, level, strength, next }: LampProps) {
  const k = strength === 'ghost' ? 0.5 : 1
  const inset = Math.min(rx, ry) > 20 ? 7 : 3
  return (
    <g data-lamp={name} data-strength={strength}>
      {level > 0 && <g opacity={strength === 'ghost' ? Math.min(1, level * 2) : level}>
        {strength === 'accent' && <ellipse className="kit-halo" cx={cx} cy={cy} rx={rx + 3} ry={ry + 3} />}
        <ellipse className="kit-lit" cx={cx} cy={cy} rx={rx * k} ry={ry * k} />
      </g>}
      {next && <ellipse className="kit-next" cx={cx} cy={cy} rx={rx - inset} ry={ry - inset} />}
    </g>
  )
})

const Drum = memo(function Drum({ cx, cy, rx, ry, deep, snare = false }: Spot & { deep: number; snare?: boolean }) {
  const arc = `a${rx} ${ry} 0 0 0 ${rx * 2} 0`
  return (
    <g transform={`translate(${cx} ${cy})`}>
      <path className={snare ? 'kit-lug' : 'kit-shell'} d={`M${-rx} 0v${deep}${arc}v${-deep}z`} />
      <path className="kit-hoop" d={`M${-rx} ${deep}${arc}`} />
      {[-0.91, -0.57, 0, 0.57, 0.91].map((u) => (
        <g key={u} transform={`translate(${u * rx} ${ry * Math.sqrt(1 - u * u)})`}>
          <path className="kit-nut" d={`M0 0V${deep}`} />
          <rect className="kit-lug" x={-3} y={deep * 0.21} width={6} height={deep * 0.58} rx={2} />
        </g>
      ))}
      <ellipse className="kit-head" rx={rx} ry={ry} />
      <ellipse className="kit-ring" rx={rx - 5} ry={ry - 4} />
    </g>
  )
})

const Stands = memo(function Stands() {
  return (
    <g aria-hidden="true">
      <ellipse cx={225} cy={248} rx={198} ry={30} fill="var(--kit-ink)" opacity={0.06} />
      <g className="kit-poles">
        <path d="M79 51v94l-48 54m48-54 37 57M54 133v117m0-43-32 45m32-45 33 45M383 78v91l39 63m-39-63-39 63M180 112l45 46 47-46M225 142V89M126 211v31l-32 24m32-24 31 24M294 206l-8 60m103-60 8 60" />
        <path className="kit-highlight" d="M78 65v80l-48 54M53 148v102M382 83v86l39 63M293 206l-8 60m103-60 8 60" />
      </g>
      <path className="kit-feet" d="M31 199h-4m-5 53h-4m69 0h4m331-20h4M94 266h-4m67 0h4m125 0h-4m115 0h4" />
    </g>
  )
})

const Pedal = memo(function Pedal({ x }: { x: number }) {
  return (
    <g transform={`translate(${x} 246)`}>
      <path className="kit-pedal" d="M-9 0H9L14 31Q0 36-14 31Z" />
      <path className="kit-tread" d="M-5 7H5M-6 12H6M-7 17H7M-8 22H8" />
    </g>
  )
})

const Kick = memo(function Kick() {
  return (
    <g>
      <rect className="kit-shell" x={164} y={113} width={124} height={91} rx={12} />
      <circle className="kit-shell" cx={226} cy={204} r={63} />
      <circle className="kit-head" cx={226} cy={204} r={56} />
      <circle className="kit-ring" cx={226} cy={204} r={50} />
      {Array.from({ length: 10 }, (_, i) => <rect key={i} className="kit-lug" transform={`rotate(${i * 36} 226 204)`} x={223} y={140} width={6} height={9} rx={2} />)}
    </g>
  )
})

const finishes = {
  bronze: ['bronze', 'satin', 'glint', 'satin', 'bronze', 'satin', 'glint', 'satin', 'bronze'],
  chrome: ['steel', 'white', 'metal', 'steel', 'edge', 'white', 'steel'],
  lacquer: ['ink', 'shell', 'shine', 'shell', 'ink', 'shell'],
}

const Finishes = memo(function Finishes({ id }: { id: string }) {
  return <defs>
    {Object.entries(finishes).map(([name, stops]) => (
      <linearGradient key={name} id={id + name} y2={name === 'bronze' ? '36%' : '0%'}>
        {stops.map((tone, i) => <stop key={i} offset={i / (stops.length - 1)} stopColor={`var(--kit-${tone})`} />)}
      </linearGradient>
    ))}
    <radialGradient id={id + 'skin'} cx="45%" cy="56%" r="56%">
      <stop offset="0.7" stopColor="var(--kit-head)" /><stop offset="1" stopColor="var(--kit-edge)" />
    </radialGradient>
  </defs>
})

const Cymbal = memo(function Cymbal({ cx, cy, rx, ry, bell = true }: Spot & { bell?: boolean }) {
  return (
    <g transform={`translate(${cx} ${cy})`}>
      <ellipse className="kit-under" cy={3} rx={rx} ry={ry} />
      <ellipse className="kit-cymbal" rx={rx} ry={ry} />
      {[0.37, 0.45, 0.55, 0.65, 0.74, 0.82, 0.9, 0.95].map((r) => <ellipse key={r} className="kit-groove" rx={rx * r} ry={ry * r} />)}
      {bell && <>
        <ellipse className="kit-cymbal" cy={-3} rx={rx * 0.25} ry={ry * 0.31} />
        <ellipse className="kit-beater" cy={-6} rx={5} ry={2.6} />
        <path className="kit-nut" d="M0 -6v-6m-3 0h6" />
      </>}
    </g>
  )
})

const HAT_NAME: Record<Hat, string> = { closed: '하이햇', open: '하이햇 열림', pedal: '하이햇 페달' }
const CRASH = { cx: 79, cy: 51, rx: 68, ry: 32 }
const SPLASH = { cx: 181, cy: 27, rx: 39, ry: 17 }
const CHINA = { cx: 302, cy: 29, rx: 48, ry: 17 }
const RIDE = { cx: 383, cy: 80, rx: 60, ry: 34 }
const HAT = { cx: 54, cy: 133, rx: 48, ry: 23 }
const SNARE = { cx: 124, cy: 199, rx: 55, ry: 34 }
const HIGH = { cx: 178, cy: 99, rx: 43, ry: 27 }
const MID = { cx: 272, cy: 99, rx: 47, ry: 29 }
const FLOOR = { cx: 340, cy: 193, rx: 59, ry: 37 }
const KICK = { cx: 226, cy: 204, rx: 56, ry: 56 }

const Name = ({ x, y, children }: { x: number; y: number; children: string }) => <text className="kit-name" x={x} y={y}>{children}</text>

/** 드럼 의자에서 내려다본 세트. 악보가 치라고 한 곳을 보여 주며, 들은 소리를 뜻하지 않는다. */
export function Kit({ state, extras, mirrored = false, label = '드럼 세트' }: { state: KitState; extras: Extras; mirrored?: boolean; label?: string }) {
  const id = useId()
  const paint = useMemo(() => Object.fromEntries([...Object.keys(finishes), 'skin'].map((key) => [`--${key}`, `url(#${id}${key})`])) as CSSProperties, [id])
  const lamp = (name: Instrument, spot: Spot) => <Lamp name={name} {...spot} level={Math.round((state.lit[name]?.level ?? 0) * 20) / 20} strength={state.lit[name]?.strength} next={state.next.includes(name)} />
  const x = (spot: Spot) => mirrored ? 448 - spot.cx : spot.cx
  const lift = state.hat === 'open' ? 14 : 0
  const beater = 226 - 12 * (state.lit.kick?.level ?? 0)
  return (
    <svg style={paint} className="kit" viewBox="0 0 448 284" role="img" aria-label={label}>
      <Finishes id={id} />
      <g transform={mirrored ? 'translate(448 0) scale(-1 1)' : undefined}>
        <Stands />
        <g className="kit-poles">{extras.splash && <path d="M181 28V90" />}{extras.china && <path d="M302 34V90" />}</g>
        {extras.china && <g transform={`rotate(8 ${CHINA.cx} ${CHINA.cy})`}><Cymbal {...CHINA} />{lamp('china', CHINA)}</g>}
        {extras.splash && <g transform={`rotate(-6 ${SPLASH.cx} ${SPLASH.cy})`}><Cymbal {...SPLASH} />{lamp('splash', SPLASH)}</g>}
        <g transform={`rotate(-9 ${CRASH.cx} ${CRASH.cy})`}><Cymbal {...CRASH} />{lamp('crash', CRASH)}</g>
        <Kick />
        {lamp('kick', KICK)}
        <Pedal x={226} />
        <path className="kit-rod" d={`M226 252V${beater}`} /><circle className="kit-beater" cx={226} cy={beater} r={8} />
        <Drum {...HIGH} deep={27} />{lamp('high_tom', HIGH)}
        <Drum {...MID} deep={30} />{lamp('mid_tom', MID)}
        <g transform={`rotate(9 ${RIDE.cx} ${RIDE.cy})`}><Cymbal {...RIDE} />{lamp('ride', RIDE)}{lamp('ride_bell', { ...RIDE, cy: RIDE.cy - 4, rx: 19, ry: 12 })}</g>
        <Drum {...FLOOR} deep={46} />{lamp('floor_tom', FLOOR)}
        <Pedal x={54} />{lamp('pedal_hat', { cx: 53, cy: 263, rx: 14, ry: 15 })}
        <Cymbal {...HAT} cy={HAT.cy + 7} bell={false} />
        <g data-hat={state.hat} transform={lift ? `translate(0 ${-lift}) rotate(-5 ${HAT.cx} ${HAT.cy})` : undefined}><Cymbal {...HAT} />{lamp('closed_hat', HAT)}{lamp('open_hat', HAT)}</g>
        <Drum {...SNARE} deep={18} snare />{lamp('snare', SNARE)}
        {lamp('side_stick', SNARE)}
        {(state.lit.side_stick?.level ?? 0) > 0 && <path className="kit-stick" d="M78 186l98 28" />}
      </g>
      <g className="kit-names">
        <Name x={x(HIGH)} y={104}>스몰 탐</Name><Name x={x(MID)} y={104}>미들 탐</Name><Name x={x(FLOOR)} y={198}>플로어 탐</Name>
        <Name x={x(SNARE)} y={204}>{state.lit.side_stick ? NAMES.side_stick : NAMES.snare}</Name><Name x={x(KICK)} y={196}>킥</Name>
        <Name x={x(CRASH)} y={69}>크래시</Name><Name x={x(RIDE)} y={98}>{state.lit.ride_bell ? NAMES.ride_bell : NAMES.ride}</Name><Name x={x(HAT) + (state.hat === 'closed' ? 0 : mirrored ? -6 : 6)} y={147 - lift}>{HAT_NAME[state.hat]}</Name>
        {extras.china && <Name x={x(CHINA)} y={45}>차이나</Name>}{extras.splash && <Name x={x(SPLASH)} y={41}>스플래시</Name>}
      </g>
    </svg>
  )
}
