import { useMemo, useState, type CSSProperties } from 'react'
import { MinusIcon, PlusIcon } from '@phosphor-icons/react'
import { KIT_SIZE, kitExtras, kitSize, NAMES, type Hit, type KitState } from '../domain/kit'
import { readPref, writePref } from '../data/prefs'
import { Kit } from './Kit'

/** 드럼 그림과 크기 조절. 고른 크기는 이 기기에 남는다. */
export function KitPanel({ state, events }: { state: KitState; events: readonly Hit[] }) {
  const extras = useMemo(() => kitExtras(events), [events])
  const [size, setSize] = useState(() => kitSize(readPref('kit.size'), matchMedia('(max-width: 719px)').matches ? KIT_SIZE.phone : KIT_SIZE.usual))
  const change = (value: number) => {
    const next = kitSize(value)
    setSize(next)
    writePref('kit.size', next)
  }
  return (
    <section className="kit-panel" aria-label="드럼 그림">
      <div className="kit-stage"><div className="kit-fit" style={{ '--kit-size': `${size}%` } as CSSProperties}><Kit state={state} extras={extras} /></div></div>
      <p className="kit-now"><span className="muted">칠 곳</span> {state.now.map((name) => NAMES[name]).join(' + ') || '–'}</p>
      <div className="kit-size">
        <button type="button" className="round" aria-label="드럼 그림 작게" aria-disabled={size <= KIT_SIZE.min} onClick={() => change(size - KIT_SIZE.step)}><MinusIcon size={20} weight="bold" aria-hidden="true" /></button>
        <input type="range" aria-label="드럼 그림 크기" aria-valuetext={`${size}%`} min={KIT_SIZE.min} max={KIT_SIZE.max} step={KIT_SIZE.step} value={size} onChange={(e) => change(e.target.valueAsNumber)} />
        <button type="button" className="round" aria-label="드럼 그림 크게" aria-disabled={size >= KIT_SIZE.max} onClick={() => change(size + KIT_SIZE.step)}><PlusIcon size={20} weight="bold" aria-hidden="true" /></button>
      </div>
    </section>
  )
}
