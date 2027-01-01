import { useEffect, useRef, useState } from 'react'
import { deleteEntry, getHistory, getPracticeResult, getReplayScore, type History, type PracticeLog, type PracticeStatus } from '../../data/records'

type Load<T> = { data?: T; error?: string }
const loadError = (error: unknown) => error instanceof Error ? error.message : '자료를 불러오지 못했어요.'

export function useHistory() {
  const [history, setHistory] = useState<Load<History>>({})
  const [request, setRequest] = useState(0)
  const [deleting, setDeleting] = useState<PracticeLog>()
  const [action, setAction] = useState({ message: '', failed: false })
  function reload() {
    setHistory({})
    setRequest(value => value + 1)
  }
  useEffect(() => {
    const controller = new AbortController()
    void getHistory(controller.signal).then(data => {
      if (!controller.signal.aborted) setHistory({ data })
    }).catch(error => {
      if (!controller.signal.aborted) setHistory({ error: loadError(error) })
    })
    return () => controller.abort()
  }, [request])

  async function remove(row: PracticeLog) {
    setDeleting(row)
    setAction({ message: '', failed: false })
    try {
      await deleteEntry(row)
      setHistory(current => current.data ? { data: { ...current.data, rows: current.data.rows.filter(item => item !== row) } } : current)
      setAction({ message: '기록을 삭제했어요.', failed: false })
    } catch {
      setAction({ message: '기록을 삭제하지 못했어요. 다시 시도해 주세요.', failed: true })
    } finally {
      setDeleting(undefined)
    }
  }
  return { ...history, deleting, action, remove, reload }
}

export function usePracticeResult(job: string, practice: string) {
  const [result, setResult] = useState<Load<PracticeStatus>>({})
  const [request, setRequest] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    async function poll() {
      try {
        const data = await getPracticeResult(job, practice, controller.signal)
        if (controller.signal.aborted) return
        setResult({ data })
        if (data.status !== 'done' && data.status !== 'failed') timer = setTimeout(() => void poll(), 1000)
      } catch (error) {
        if (!controller.signal.aborted) setResult({ error: loadError(error) })
      }
    }
    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [job, practice, request])
  const reload = () => {
    setResult({})
    setRequest(value => value + 1)
  }
  return { ...result, reload }
}

export function useReplayScore(job: string) {
  const [score, setScore] = useState<Load<Awaited<ReturnType<typeof getReplayScore>>>>({})
  useEffect(() => {
    const controller = new AbortController()
    void getReplayScore(job, controller.signal).then(data => {
      if (!controller.signal.aborted) setScore({ data })
    }).catch(error => {
      if (!controller.signal.aborted) setScore({ error: loadError(error) })
    })
    return () => controller.abort()
  }, [job])
  return score
}

export function useRecordingDownload(file?: File) {
  const link = useRef<HTMLAnchorElement>(null)
  useEffect(() => {
    const target = link.current
    if (!file || !target) return
    const next = URL.createObjectURL(file)
    target.href = next
    return () => {
      target.removeAttribute('href')
      URL.revokeObjectURL(next)
    }
  }, [file])
  return link
}
