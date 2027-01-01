import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { hasScore, pendingScore, rememberPendingScore, scoreLibrary } from '../../data/scores'
import { timeout } from '../../data/timeout'

const message = (error: unknown) => error instanceof Error ? error.message : '잠시 뒤에 다시 시도해 주세요.'
type Library = { rows?: Awaited<ReturnType<typeof scoreLibrary>>; notice?: string }

export function useScoreLibrary() {
  const [value, setValue] = useState<Library>({})
  const [refresh, setRefresh] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    async function load() {
      let interval: number
      try {
        const rows = await scoreLibrary(timeout(controller.signal, 10000))
        if (controller.signal.aborted) return
        const pending = pendingScore()
        if (rows.some(row => row.id === pending)) rememberPendingScore(null)
        setValue({ rows })
        interval = pendingScore() || rows.some(row => row.status === 'reading') ? 1000 : 0
      } catch (error) {
        if (controller.signal.aborted) return
        setValue(previous => ({ ...previous, notice: message(error) }))
        interval = 5000
      }
      if (interval) timer = setTimeout(() => void load(), interval)
    }
    void load()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [refresh])
  return { ...value, reload: () => setRefresh(value => value + 1) }
}

export function useScoreRead<T>(load: (id: string, signal: AbortSignal) => Promise<T>, id: string, revision?: number) {
  const [attempt, setAttempt] = useState(0)
  const key = `${id}:${revision}:${attempt}`
  const [state, setState] = useState<{ key: string; value?: T; error?: string }>()
  useEffect(() => {
    const controller = new AbortController()
    const signal = timeout(controller.signal, 15000)
    void load(id, signal).then(value => {
      if (!controller.signal.aborted) setState({ key, value })
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setState({ key, error: message(error) })
    })
    return () => controller.abort()
  }, [load, id, key])
  return { ...(state?.key === key ? state : {}), reload: () => setAttempt(value => value + 1) }
}

export function useScoreAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const lock = useRef(false)
  async function run<T>(action: () => Promise<T>) {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError('')
    try { return await action() }
    catch (error) { setError(message(error)) }
    finally { lock.current = false; setBusy(false) }
  }
  return { busy, error, run }
}

const previewMedia = '(min-width: 720px)'
function subscribePreview(notify: () => void) {
  const query = matchMedia(previewMedia)
  query.addEventListener('change', notify)
  return () => query.removeEventListener('change', notify)
}
const preview = () => matchMedia(previewMedia).matches

export function useFeaturedScore(rows: Library['rows']) {
  const wide = useSyncExternalStore(subscribePreview, preview)
  return wide ? rows?.find(hasScore) : undefined
}

export function useScoreRedirect(destination?: string) {
  useEffect(() => { if (destination) location.hash = destination }, [destination])
}

export function useScoreLeaveGuard(dirty: boolean, busy = false) {
  const warning = busy ? 'PC로 보내는 중이에요. 화면을 이동할까요?' : '저장하지 않은 수정이 있어요. 고친 내용을 버리고 이동할까요?'
  useEffect(() => {
    if (!dirty && !busy) return
    let approved = ''
    const click = (event: MouseEvent) => {
      if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
      const link = event.composedPath().find((node): node is HTMLAnchorElement => node instanceof HTMLAnchorElement)
      if (!link || link.download || link.target === '_blank') return
      const next = new URL(link.href)
      if (next.origin !== location.origin || next.pathname !== location.pathname || next.search !== location.search || next.hash === location.hash) return
      if (confirm(warning)) approved = next.href
      else event.preventDefault()
    }
    const hash = (event: HashChangeEvent) => {
      const allowed = approved === event.newURL
      approved = ''
      if (!allowed && !confirm(warning)) history.replaceState(history.state, '', event.oldURL)
    }
    const unload = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    document.addEventListener('click', click)
    window.addEventListener('hashchange', hash, true)
    window.addEventListener('beforeunload', unload)
    return () => {
      document.removeEventListener('click', click)
      window.removeEventListener('hashchange', hash, true)
      window.removeEventListener('beforeunload', unload)
    }
  }, [dirty, busy, warning])
  return () => !(dirty || busy) || confirm(warning)
}
