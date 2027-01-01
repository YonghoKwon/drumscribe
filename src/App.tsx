import { ChartBarIcon, MusicNotesIcon, MetronomeIcon } from '@phosphor-icons/react'
import { Records } from './features/Records'
import { Scores } from './features/Scores'
import { Tempo } from './features/Tempo'
import { Practice } from './features/Practice'
import { useRoute } from './ui/hooks/route'
import { useRetryIntent, useSession } from './ui/hooks/practice'

const TABS = [
  { id: 'practice', label: '연습', Icon: MetronomeIcon },
  { id: 'scores', label: '악보', Icon: MusicNotesIcon },
  { id: 'records', label: '기록', Icon: ChartBarIcon },
] as const

export function App() {
  const route = useRoute()
  const session = useSession()
  const page = route.split(/[/?]/)[0]
  const tab = TABS.find((t) => t.id === page) ?? TABS[0]
  const retry = useRetryIntent()
  const recording = session.takes.find(take => session.uploads[take.id]?.result === '#/' + route)
  return (
    <div className="app">
      <header className="side">
        <a className="brand" href="#/practice"><img src={`${import.meta.env.BASE_URL}icon.svg`} alt="" width={34} height={34} /><span>drumscribe</span> <small className="num">v{import.meta.env.VITE_APP_VERSION}</small></a>
        <nav aria-label="주 메뉴">{TABS.map(({ id, label, Icon }) => <a key={id} href={`#/${id}`} aria-current={id === tab.id ? 'page' : undefined}><Icon size={24} weight={id === tab.id ? 'fill' : 'regular'} aria-hidden="true" />{label}</a>)}</nav>
      </header>
      <main key={route} onClick={retry.arm}>
        {page === 'tempo' ? <Tempo /> :
          page === 'scores' ? <Scores route={route} /> :
            page === 'records' ? <Records route={route} recording={recording?.file} /> :
              <Practice session={session} route={route} consumeRetry={retry.consume} />}
      </main>
    </div>
  )
}
