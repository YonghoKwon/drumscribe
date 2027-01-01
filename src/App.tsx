import { ChartBarIcon, MusicNotesIcon, MetronomeIcon } from '@phosphor-icons/react'
import { Practice, Records, Scores } from './features/Pages'
import { useRoute } from './ui/hooks/route'

const TABS = [
  { id: 'practice', label: '연습', Icon: MetronomeIcon, Page: Practice },
  { id: 'scores', label: '악보', Icon: MusicNotesIcon, Page: Scores },
  { id: 'records', label: '기록', Icon: ChartBarIcon, Page: Records },
] as const

export function App() {
  const route = useRoute()
  const tab = TABS.find((t) => t.id === route) ?? TABS[0]
  return (
    <div className="app">
      <header className="side">
        <a className="brand" href="#/practice"><img src={`${import.meta.env.BASE_URL}icon.svg`} alt="" width={34} height={34} /><span>drumscribe</span> <small className="num">v{import.meta.env.VITE_APP_VERSION}</small></a>
        <nav aria-label="주 메뉴">{TABS.map(({ id, label, Icon }) => <a key={id} href={`#/${id}`} aria-current={id === tab.id ? 'page' : undefined}><Icon size={24} weight={id === tab.id ? 'fill' : 'regular'} aria-hidden="true" />{label}</a>)}</nav>
      </header>
      <main><tab.Page /></main>
    </div>
  )
}
