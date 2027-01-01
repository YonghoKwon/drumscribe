import { useEffect, useRef, useState } from 'react'
import { TempoCapture } from '../../audio/tempo'
import { MAX_SECONDS } from '../../../frontend/beat-report.mjs'
import {
  openTempoRecord, openTempoRecording, readTempoRun, saveTempoRecord, sendTempoTake, tempoAudioUrl, tempoScores,
  TempoRequestError, type TempoRequest,
} from '../../data/tempo'
import type { TempoAnalysis, TempoFrame, TempoSettings, TempoTake } from '../../domain/tempo'

type View =
  | { phase: 'setup'; error?: string }
  | { phase: 'starting' }
  | { phase: 'recording'; frame: TempoFrame }
  | { phase: 'analysing'; message: string; unsaved: boolean }
  | { phase: 'opening' }
  | { phase: 'stored'; take: TempoTake }
  | { phase: 'failed'; error: string; take: TempoTake; notice: string }
  | { phase: 'result'; analysis: TempoAnalysis; notice: string; error?: string; saving?: boolean; saveFailed?: boolean }

function message(error: unknown) {
  if (error instanceof DOMException) {
    if (error.name === 'NotAllowedError') return '마이크 권한을 허용하거나 녹음 파일을 선택해 주세요.'
    if (error.name === 'NotReadableError' || error.name === 'NotFoundError' || error.name === 'OverconstrainedError') {
      return '마이크 연결을 확인하거나 녹음 파일을 선택해 주세요.'
    }
    if (error.name === 'TimeoutError') return '응답 시간이 길어졌어요. 연결을 확인하고 다시 시도해 주세요.'
  }
  if (error instanceof TypeError) return '분석 도구에 연결하지 못했어요. 다시 시도해 주세요.'
  return error instanceof Error ? error.message : '문제가 생겼어요. 다시 시도해 주세요.'
}

function pause(signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    signal.throwIfAborted()
    const cancel = () => {
      clearTimeout(timer)
      reject(signal.reason)
    }
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', cancel)
      resolve()
    }, 500)
    signal.addEventListener('abort', cancel, { once: true })
  })
}

function makeTake(file: File, settings: TempoSettings): TempoTake {
  const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, '0')).join('')
  return { id, file, settings: { ...settings, title: settings.scoreId ? settings.title : file.name } }
}

function confirmDiscard() {
  return window.confirm('이 점검을 떠나면 이 녹음이 사라져요. 이동할까요?')
}

export function useTempo(request: TempoRequest, keeps: boolean, storedId?: string, logId?: string) {
  const [view, setView] = useState<View>({ phase: storedId || logId ? 'opening' : 'setup' })
  const active = useRef<{ finish: (notice?: string) => void; close: () => void } | null>(null)
  const analysis = useRef<{ controller: AbortController; cancel: () => void } | null>(null)
  const keeping = useRef<AbortController | null>(null)

  useEffect(() => {
    const hidden = () => { if (document.hidden) active.current?.finish('화면이 가려져 그때까지 분석했어요.') }
    const leave = () => {
      active.current?.close()
      analysis.current?.controller.abort()
      keeping.current?.abort()
    }
    document.addEventListener('visibilitychange', hidden)
    window.addEventListener('pagehide', leave)
    return () => {
      document.removeEventListener('visibilitychange', hidden)
      window.removeEventListener('pagehide', leave)
      leave()
    }
  }, [])

  useEffect(() => {
    if (!keeps || (!logId && !storedId)) return
    const controller = new AbortController()
    const { signal } = controller
    const load = storedId
      ? openTempoRecording(request, storedId, signal).then(take => ({ phase: 'stored', take }) satisfies View)
      : openTempoRecord(request, logId!, signal).then(result => ({ phase: 'result', analysis: result, notice: '' }) satisfies View)
    void load.then(result => {
      if (!signal.aborted) setView(result)
    }).catch(error => {
      if (!signal.aborted) setView({ phase: 'setup', error: message(error) })
    })
    return () => controller.abort()
  }, [keeps, storedId, logId, request])

  const unsaved = view.phase === 'recording' || (view.phase === 'analysing' && view.unsaved)
    || (view.phase === 'failed' && Boolean(view.take.file))
    || (view.phase === 'result' && Boolean(view.analysis.file && !view.analysis.recordingId))
  useEffect(() => {
    if (!unsaved) return
    let current = window.location.href
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault() }
    const navigate = (event: Event) => {
      const next = window.location.href
      if (next === current) return
      if (confirmDiscard()) {
        current = next
        return
      }
      window.history.replaceState(window.history.state, '', current)
      event.stopImmediatePropagation()
    }
    window.addEventListener('beforeunload', warn)
    window.addEventListener('popstate', navigate, true)
    window.addEventListener('hashchange', navigate, true)
    return () => {
      window.removeEventListener('beforeunload', warn)
      window.removeEventListener('popstate', navigate, true)
      window.removeEventListener('hashchange', navigate, true)
    }
  }, [unsaved])

  async function keep(result: TempoAnalysis, notice: string) {
    if (keeping.current) return
    const controller = new AbortController()
    keeping.current = controller
    setView({ phase: 'result', analysis: result, notice, saving: true })
    try {
      await saveTempoRecord(request, result, controller.signal)
      if (!controller.signal.aborted) setView({ phase: 'result', analysis: result, notice })
    } catch {
      if (!controller.signal.aborted) setView({
        phase: 'result', analysis: result, notice, error: '박자 기록을 저장하지 못했어요.', saveFailed: true,
      })
    } finally {
      if (keeping.current === controller) keeping.current = null
    }
  }

  async function analyse(take: TempoTake, notice = '') {
    if (analysis.current) return
    if (take.file && take.file.size <= 44) {
      setView({ phase: 'failed', error: '녹음된 소리가 없어요. 마이크를 확인하거나 다른 파일을 선택해 주세요.', take, notice })
      return
    }
    if (take.file && take.file.size > 128 * 1024 * 1024) {
      setView({ phase: 'failed', error: '파일이 너무 커요. 128MB까지 분석할 수 있어요.', take, notice })
      return
    }
    const controller = new AbortController()
    const signal = controller.signal
    analysis.current = { controller, cancel: () => {
      analysis.current = null
      controller.abort()
      setView({ phase: 'failed', error: '결과 확인을 멈췄어요. 이 녹음을 다시 분석할 수 있어요.', take, notice })
    } }
    setView({ phase: 'analysing', message: keeps ? '녹음을 보내고 있어요.' : '분석 도구를 준비하고 있어요.', unsaved: Boolean(take.file) })
    try {
      const receipt = await sendTempoTake(request, take, keeps, signal)
      const expiresAt = Date.now() + 10 * 60 * 1000
      while (Date.now() < expiresAt) {
        await pause(signal)
        const run = await readTempoRun(request, receipt, signal)
        signal.throwIfAborted()
        if (run.status === 'failed') throw new Error(run.error || '분석하지 못했어요.')
        if (run.status !== 'done') {
          const progress = run.status === 'queued' ? '순서를 기다리고 있어요.' : '박자를 살펴보고 있어요.'
          setView({ phase: 'analysing', message: run.message || progress, unsaved: Boolean(take.file && receipt.recording_id !== take.id) })
          continue
        }
        if (run.result?.state !== 'ok') throw new Error('분석하려면 16박 이상, 24타 이상 연주해 주세요.')
        const result = {
          report: run.result, file: take.file, title: take.settings.title,
          recordingId: keeps && receipt.recording_id === take.id ? take.id : undefined,
        }
        const note = [notice, keeps && !result.recordingId ? '녹음을 PC에 보관하지 못했어요. 필요하면 내려받아 주세요.' : ''].filter(Boolean).join(' ')
        if (keeps) void keep(result, note)
        else setView({ phase: 'result', analysis: result, notice: note })
        return
      }
      throw new Error('분석 결과를 기다리는 시간이 길어졌어요. 잠시 뒤 다시 해 주세요.')
    } catch (error) {
      if (!signal.aborted) {
        const withoutScore = error instanceof TempoRequestError && error.status === 404 && take.settings.scoreId
        const next = withoutScore ? { ...take, settings: {
          ...take.settings, scoreId: undefined, startBar: undefined, title: take.file?.name ?? '악보 없이',
        } } : take
        setView({ phase: 'failed', take: next, notice, error: message(error) })
      }
    } finally {
      if (analysis.current?.controller === controller) analysis.current = null
    }
  }

  function start(settings: TempoSettings) {
    if (active.current) return
    let capture: TempoCapture
    let ticker: ReturnType<typeof setInterval> | undefined
    let clicks: ReturnType<typeof setInterval> | undefined
    let started = false
    const close = (preserve = false) => {
      active.current = null
      clearInterval(ticker)
      clearInterval(clicks)
      return capture.close(preserve)
    }
    const run = {
      close: () => { close() },
      finish: (notice = '') => {
        if (active.current !== run) return
        try {
          const file = close(started)
          if (file) void analyse(makeTake(file, settings), notice)
          else setView({ phase: 'setup', error: notice || undefined })
        } catch (error) {
          setView({ phase: 'setup', error: message(error) })
        }
      },
    }
    try { capture = new TempoCapture(settings, run.finish) }
    catch (error) { setView({ phase: 'setup', error: message(error) }); return }
    active.current = run
    setView({ phase: 'starting' })
    void capture.begin().then(() => {
      if (active.current !== run) return
      started = true
      const draw = () => {
        const frame = capture.frame()
        if (frame.elapsed >= MAX_SECONDS) run.finish('녹음 제한인 10분까지 분석했어요.')
        else setView({ phase: 'recording', frame })
      }
      ticker = setInterval(draw, 100)
      if (settings.click) {
        clicks = setInterval(() => capture.pumpClick(), 25)
        capture.pumpClick()
      }
      draw()
    }).catch(error => {
      if (active.current !== run) return
      close()
      setView({ phase: 'setup', error: message(error) })
    })
  }

  return {
    view, start, stop: () => active.current?.finish(), cancel: () => analysis.current?.cancel(),
    file: (file: File, settings: TempoSettings) => void analyse(makeTake(file, settings)),
    retry: () => {
      if (view.phase === 'failed') void analyse(view.take, view.notice)
      else if (view.phase === 'stored') void analyse(view.take)
    },
    retrySave: () => { if (view.phase === 'result') void keep(view.analysis, view.notice) },
    error: (error: string) => setView({ phase: 'setup', error }),
    reset: () => {
      if (unsaved && !confirmDiscard()) return
      keeping.current?.abort()
      keeping.current = null
      setView({ phase: 'setup' })
    },
  }
}

export function useTempoScores(request: TempoRequest, enabled: boolean) {
  const [choices, setChoices] = useState<Awaited<ReturnType<typeof tempoScores>>>([])
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    void tempoScores(request, controller.signal).then(rows => {
      if (!controller.signal.aborted) setChoices(rows)
    }).catch(() => undefined)
    return () => controller.abort()
  }, [request, enabled])
  return choices
}

export function useTempoAudio(file?: File, recordingId?: string) {
  const player = useRef<HTMLAudioElement>(null)
  const download = useRef<HTMLAnchorElement>(null)
  useEffect(() => {
    const source = file ? URL.createObjectURL(file) : recordingId ? tempoAudioUrl(recordingId) : undefined
    if (!source) return
    if (player.current) player.current.src = source
    if (download.current) download.current.href = source
    return () => { if (file) URL.revokeObjectURL(source) }
  }, [file, recordingId])
  async function listen(time: number) {
    const audio = player.current
    if (!audio) return
    audio.currentTime = Math.max(0, time - 1)
    await audio.play()
  }
  return { player, download, listen }
}

export function useTempoFocus(phase: View['phase'], fileFirst: boolean) {
  const heading = useRef<HTMLElement>(null)
  const fileButton = useRef<HTMLButtonElement>(null)
  const previous = useRef(phase)
  useEffect(() => {
    const changed = previous.current !== phase
    previous.current = phase
    if (phase === 'setup' && fileFirst) fileButton.current?.focus()
    else if (changed) heading.current?.focus()
  }, [phase, fileFirst])
  return { heading, fileButton }
}
