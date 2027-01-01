import { useRef, useState } from 'react'
import { CaretRightIcon, ChartBarIcon, MetronomeIcon, MusicNotesIcon, PauseIcon, PlayIcon, WaveformIcon } from '@phosphor-icons/react'
import { DEMO, DEMO_BPM, DEMO_TICKS } from '../domain/demo'
import { kitState } from '../domain/kit'
import { KitPanel } from '../ui/KitPanel'
import { useLoop } from '../ui/hooks/loop'

type Door = { href: string; title: string; text: string; Icon: typeof PlayIcon }
const Doors = ({ list }: { list: readonly Door[] }) => (
  <ul className="rows">{list.map(({ href, title, text, Icon }) => (
    <li key={href}><a href={href}><span className="icon" aria-hidden="true"><Icon size={24} weight="duotone" /></span><span><strong>{title}</strong><span className="muted">{text}</span></span><CaretRightIcon size={20} weight="bold" aria-hidden="true" /></a></li>
  ))}</ul>
)

export function Practice() {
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
      <h1>연습</h1>
      <Doors list={[
        { href: '/live.html', title: '악보 보며 연습', text: '치는 동안 빠른지 늦은지 알려 줘요', Icon: MusicNotesIcon },
        { href: '/beat.html', title: '악보 없이 박자만', text: '목표 BPM을 잘 지키는지 봐요', Icon: MetronomeIcon },
      ]} />
      <div ref={preview} className="between"><h2>드럼 그림</h2><button type="button" className="btn" aria-pressed={on} onClick={toggle}>{on ? <PauseIcon size={20} weight="fill" aria-hidden="true" /> : <PlayIcon size={20} weight="fill" aria-hidden="true" />}예시 리듬</button></div>
      <KitPanel state={state} events={DEMO} />
    </div>
  )
}
export const Scores = () => (
  <div className="stack">
    <h1>악보</h1>
    <Doors list={[
      { href: '/scores.html', title: '내 악보', text: 'PDF 악보를 더하고 확인해요', Icon: MusicNotesIcon },
      { href: '/', title: '음원으로 악보 만들기', text: '녹음이나 음원 파일을 드럼 악보로 옮겨요', Icon: WaveformIcon },
    ]} />
  </div>
)
export const Records = () => (
  <div className="stack">
    <h1>기록</h1>
    <Doors list={[
      { href: '/live.html', title: '악보 연습 기록', text: '악보를 고르면 지난 결과가 보여요', Icon: ChartBarIcon },
      { href: '/beat.html', title: '박자 연습 기록', text: '저장한 박자 점검을 다시 봐요', Icon: MetronomeIcon },
    ]} />
  </div>
)
