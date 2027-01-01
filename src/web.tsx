import { useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import 'wanted-sans/fonts/webfonts/variable/split/WantedSansVariable.css'
import '@fontsource-variable/anybody/wdth.css'
import './styles/tokens.css'
import './styles/app.css'
import './styles/practice.css'
import './styles/browser.css'
import { browserEdition, type BrowserEdition, type Pdf } from './data/browser-edition'
import { Tempo } from './features/Tempo'

function BrowserPractice({ api }: { api: BrowserEdition }) {
  const [scores, setScores] = useState<Pdf[]>([])
  const [choice, setChoice] = useState('')
  const [notice, setNotice] = useState('')
  const [reading, setReading] = useState(false)
  const preview = useRef<HTMLDialogElement>(null)
  const paper = useRef<HTMLDivElement>(null)
  const selected = scores.find(item => item.id === choice)

  async function read(file: File) {
    setNotice('이 브라우저에서 PDF를 읽고 있어요.')
    setReading(true)
    try {
      const result = await api.readPdf(file, setNotice)
      setScores(previous => [...previous, result])
      setChoice(result.id)
      setNotice('')
    } catch (error) {
      setNotice(error instanceof Error ? error.message : '악보를 읽지 못했어요.')
    } finally { setReading(false) }
  }
  async function show() {
    if (!paper.current || !selected) return
    const container = document.createElement('div')
    paper.current.replaceChildren(container)
    preview.current?.showModal()
    try { await api.drawPdf(selected.id, container) }
    catch { container.textContent = '악보를 그리지 못했어요. 분석에는 사용할 수 있어요.' }
  }

  return <main className="browser-edition stack">
    <header className="between">
      <a className="brand" href="./"><img src="./icon.svg" width="34" height="34" alt="" />drumscribe <small>v{import.meta.env.VITE_APP_VERSION}</small></a>
      <a className="practice-link" href="./licenses.html" target="_blank" rel="noreferrer">라이선스</a>
    </header>
    <p className="muted">녹음과 악보는 이 기기에서만 처리해요. 새로고침 전에 녹음을 저장하세요. 한 번에 최대 10분, 128MB까지 분석해요.</p>
    <section className="practice practice-card" aria-label="기준 악보">
      <div className="between">
        <label className="btn file-choice">PDF 악보 넣기
          <input type="file" accept=".pdf,application/pdf" disabled={reading} onChange={event => {
            const file = event.target.files?.[0]
            event.target.value = ''
            if (file) void read(file)
          }} />
        </label>
        {reading && <button className="btn" onClick={api.cancelPdf}>읽기 취소</button>}
        {scores.length > 0 && <select aria-label="기준 악보 선택" value={choice} onChange={event => setChoice(event.target.value)}>
          <option value="">악보 없이</option>
          {scores.map(row => <option value={row.id} key={row.id}>{row.title}</option>)}
        </select>}
      </div>
      {notice && <p role="status">{notice}</p>}
      {selected && <>
        <div className="between">
          <p>{selected.bars}마디 · {Math.round(selected.bpm)} BPM · 확인 필요 {selected.checks.length}마디</p>
          <div className="actions">
            <button className="btn" onClick={() => void show()}>악보 보기</button>
            <button className="btn" onClick={() => {
              api.forgetPdf(selected.id)
              setScores(scores.filter(item => item.id !== selected.id))
              setChoice('')
            }}>빼기</button>
          </div>
        </div>
        <dialog ref={preview} aria-label="가져온 악보" className="web-paper">
          <div className="between"><h2>{selected.title}</h2><button className="btn" onClick={() => preview.current?.close()}>닫기</button></div>
          {selected.checks.map(check => <p key={check.bar}>{check.bar}마디 · {check.reasons.join(' · ')}</p>)}
          <div ref={paper} className="web-notation" />
        </dialog>
      </>}
    </section>
    <Tempo request={api.request} keeps={false} standalone scoreId={choice || undefined} scoreTitle={selected?.title} />
    <a className="practice-link" href="./classic.html">이전 박자 점검 열기</a>
  </main>
}

const root = createRoot(document.getElementById('root')!)
browserEdition().then(api => root.render(<BrowserPractice api={api} />)).catch(() => {
  root.render(<main><h1>분석 도구를 열지 못했어요</h1><a className="practice-link" href="./classic.html">이전 박자 점검 열기</a></main>)
})
