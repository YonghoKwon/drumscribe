import { memo } from 'react'
import { NAMES, type Extras, type Hat, type Instrument, type KitState, type Lit } from '../domain/kit'

type Spot = { cx: number; cy: number; rx: number; ry: number }
type LampProps = Spot & { name: Instrument; level: number; strength: Lit['strength'] | undefined; next: boolean }

/** 고스트는 가운데만, 보통은 전체, 악센트는 바깥 고리까지 켜진다. 색을 못 가려도 세기가 보인다. */
const Lamp = memo(function Lamp({ name, cx, cy, rx, ry, level, strength, next }: LampProps) {
  const k = strength === 'ghost' ? 0.5 : 1
  const inset = Math.min(rx, ry) > 20 ? 7 : 3
  return (
    <g data-lamp={name} data-strength={strength}>
      {next && level === 0 && <ellipse className="kit-next" cx={cx} cy={cy} rx={rx - inset} ry={ry - inset} />}
      {level > 0 && <g opacity={strength === 'ghost' ? Math.min(1, level * 2) : level}>
        {strength === 'accent' && <ellipse className="kit-halo" cx={cx} cy={cy} rx={rx + 7} ry={ry + 7} />}
        <ellipse className="kit-lit" cx={cx} cy={cy} rx={rx * k} ry={ry * k} />
      </g>}
    </g>
  )
})

const Drum = memo(function Drum({ cx, cy, rx, ry, deep }: Spot & { deep: number }) {
  const body = `M${cx - rx} ${cy}v${deep}a${rx} ${ry} 0 0 0 ${rx * 2} 0v${-deep}z`
  const low = (u: number) => cy + ry * Math.sqrt(1 - u * u)
  return (
    <g>
      <path className="kit-shell" d={body} />
      <path className="kit-shine" d={`M${cx - rx * 0.86} ${low(0.86)}v${deep}A${rx} ${ry} 0 0 0 ${cx - rx * 0.5} ${low(0.5) + deep}v${-deep}A${rx} ${ry} 0 0 1 ${cx - rx * 0.86} ${low(0.86)}z`} />
      {[-0.28, 0.28, 0.76].map((u) => <rect key={u} className="kit-lug" x={cx + u * rx - 2} y={low(u) + deep * 0.3} width={4} height={deep * 0.42} rx={2} />)}
      <path className="kit-hoop" d={`M${cx - rx} ${cy + deep}a${rx} ${ry} 0 0 0 ${rx * 2} 0`} />
      <ellipse className="kit-head" cx={cx} cy={cy} rx={rx} ry={ry} />
    </g>
  )
})

const Cymbal = memo(function Cymbal({ cx, cy, rx, ry, bell = true }: Spot & { bell?: boolean }) {
  return (
    <g>
      <ellipse className="kit-under" cx={cx} cy={cy + 3.5} rx={rx} ry={ry} />
      <ellipse className="kit-cymbal" cx={cx} cy={cy} rx={rx} ry={ry} />
      {[0.78, 0.56].map((k) => <ellipse key={k} className="kit-groove" cx={cx} cy={cy} rx={rx * k} ry={ry * k} />)}
      {bell && <ellipse className="kit-bell" cx={cx} cy={cy} rx={rx * 0.27} ry={ry * 0.3} />}
    </g>
  )
})

const HAT_NAME: Record<Hat, string> = { closed: '하이햇', open: '하이햇 열림', pedal: '하이햇 페달' }
const CRASH = { cx: 92, cy: 58, rx: 62, ry: 25 }
const SPLASH = { cx: 181, cy: 27, rx: 31, ry: 12 }
const CHINA = { cx: 316, cy: 32, rx: 48, ry: 17 }
const RIDE = { cx: 384, cy: 103, rx: 60, ry: 27 }
const HAT = { cx: 54, cy: 141, rx: 48, ry: 17 }
const SNARE = { cx: 124, cy: 199, rx: 55, ry: 34 }
const HIGH = { cx: 178, cy: 99, rx: 43, ry: 27 }
const MID = { cx: 272, cy: 99, rx: 47, ry: 29 }
const FLOOR = { cx: 340, cy: 193, rx: 59, ry: 37 }
const KICK = { cx: 226, cy: 204, rx: 56, ry: 56 }

const Name = ({ x, y, children, on = false }: { x: number; y: number; children: string; on?: boolean }) => <text className={on ? 'kit-name on' : 'kit-name'} x={x} y={y}>{children}</text>

/** 드럼 의자에서 내려다본 세트. 악보가 치라고 한 곳을 보여 주며, 들은 소리를 뜻하지 않는다. */
export function Kit({ state, extras, label = '드럼 세트' }: { state: KitState; extras: Extras; label?: string }) {
  const lamp = (name: Instrument, spot: Spot) => <Lamp name={name} {...spot} level={Math.round((state.lit[name]?.level ?? 0) * 20) / 20} strength={state.lit[name]?.strength} next={state.next.includes(name)} />
  const lift = state.hat === 'open' ? 11 : 0
  return (
    <svg className="kit" viewBox="0 0 448 284" role="img" aria-label={label}>
      <g className="kit-poles"><path d="M92 60V150M54 140v116M384 104V232M198 128l18 26M254 130l-16 24" />{extras.splash && <path d="M181 28V90" />}{extras.china && <path d="M316 34V90" />}</g>
      {extras.china && <g transform={`rotate(8 ${CHINA.cx} ${CHINA.cy})`}><Cymbal {...CHINA} />{lamp('china', CHINA)}</g>}
      {extras.splash && <g transform={`rotate(-6 ${SPLASH.cx} ${SPLASH.cy})`}><Cymbal {...SPLASH} />{lamp('splash', SPLASH)}</g>}
      <g transform={`rotate(-9 ${CRASH.cx} ${CRASH.cy})`}><Cymbal {...CRASH} />{lamp('crash', CRASH)}</g>
      <circle className="kit-shell" cx={KICK.cx} cy={KICK.cy} r={65} />
      <circle className="kit-head" cx={KICK.cx} cy={KICK.cy} r={56} />
      {lamp('kick', KICK)}
      <path className="kit-pedal" d="M215 250h22l5 30h-32z" />
      <path className="kit-rod" d="M226 252v-22" /><circle className="kit-beater" cx={226} cy={226} r={8} />
      <Drum {...HIGH} deep={27} />{lamp('high_tom', HIGH)}
      <Drum {...MID} deep={30} />{lamp('mid_tom', MID)}
      <g transform={`rotate(9 ${RIDE.cx} ${RIDE.cy})`}><Cymbal {...RIDE} />{lamp('ride', RIDE)}{lamp('ride_bell', { ...RIDE, rx: 19, ry: 10 })}</g>
      <Drum {...FLOOR} deep={46} />{lamp('floor_tom', FLOOR)}
      <path className="kit-pedal" d="M40 252h26l6 26H34z" />{lamp('pedal_hat', { cx: 53, cy: 265, rx: 21, ry: 13 })}
      <Cymbal {...HAT} cy={HAT.cy + 7} bell={false} />
      <g data-hat={state.hat} transform={lift ? `translate(0 ${-lift}) rotate(-5 ${HAT.cx} ${HAT.cy})` : undefined}><Cymbal {...HAT} />{lamp('closed_hat', HAT)}{lamp('open_hat', HAT)}</g>
      <Drum {...SNARE} deep={22} />{lamp('snare', SNARE)}
      {lamp('side_stick', SNARE)}
      {(state.lit.side_stick?.level ?? 0) > 0 && <path className="kit-stick" d="M78 186l98 28" />}
      <g className="kit-names">
        <Name x={HIGH.cx} y={104}>스몰 탐</Name><Name x={MID.cx} y={104}>미들 탐</Name><Name x={FLOOR.cx} y={198}>플로어 탐</Name>
        <Name x={SNARE.cx} y={204}>{state.lit.side_stick ? NAMES.side_stick : NAMES.snare}</Name><Name x={KICK.cx} y={196}>킥</Name>
        <Name x={CRASH.cx} y={78}>크래시</Name><Name x={RIDE.cx} y={125}>{state.lit.ride_bell ? NAMES.ride_bell : NAMES.ride}</Name><Name x={HAT.cx} y={146 - lift}>{HAT_NAME[state.hat]}</Name>
        {extras.china && <Name x={CHINA.cx} y={45}>차이나</Name>}{extras.splash && <Name x={SPLASH.cx} y={32}>스플래시</Name>}
      </g>
    </svg>
  )
}
