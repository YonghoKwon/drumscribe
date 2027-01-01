import { useRef, useState } from 'react'
import { PauseIcon, PlayIcon } from '@phosphor-icons/react'
import { DEMO, DEMO_BPM, DEMO_TICKS } from '../domain/demo'
import { kitState } from '../domain/kit'
import { KitPanel } from '../ui/KitPanel'
import { useLoop } from '../ui/hooks/loop'

export function KitSettings() {
  const [on, setOn] = useState(false)
  const preview = useRef<HTMLDivElement>(null)
  const toggle = () => {
    if (!on && matchMedia('(max-width: 719px), (max-height: 540px)').matches) {
      preview.current?.scrollIntoView({ block: 'start' })
    }
    setOn(!on)
  }
  const state = kitState(DEMO, useLoop(on, DEMO_TICKS, DEMO_BPM), 15 / DEMO_BPM)
  return (
    <div className="stack">
      <div ref={preview} className="between"><h2>드럼 그림</h2><button type="button" className="btn" aria-pressed={on} onClick={toggle}>{on ? <PauseIcon size={20} weight="fill" aria-hidden="true" /> : <PlayIcon size={20} weight="fill" aria-hidden="true" />}예시 리듬</button></div>
      <KitPanel state={state} events={DEMO} />
    </div>
  )
}
