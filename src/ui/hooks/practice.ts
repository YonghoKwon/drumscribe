import { useEffect, useEffectEvent, useRef, useState, type MouseEvent } from 'react'
import { Session, type Options } from '../../audio/session'
import { calibrate, listMicrophones, resetCalibration, type CalibrationKind } from '../../audio/calibration'
import { library, loadSelection, newId, remember, submitTake, type Take, type Upload } from '../../data/practice'
import { readPref } from '../../data/prefs'
import { example, selectPart, type Choice, type Frame, type Mode, type Selection } from '../../domain/practice'

function describe(error: unknown) {
  if (error instanceof DOMException) {
    if (error.name === 'NotAllowedError') return '마이크 권한을 허용하거나 녹음 파일을 선택해 주세요.'
    if (error.name === 'NotFoundError' || error.name === 'NotReadableError') return '마이크 연결을 확인하거나 녹음 파일을 선택해 주세요.'
    if (error.name === 'EncodingError') return '녹음 파일을 읽지 못했어요. WAV 파일로 다시 시도해 주세요.'
  }
  return error instanceof Error ? error.message : '연습을 시작하지 못했어요.'
}

/** 마이크 연습이 끝나면 바로 정밀 점검을 맡길지. 끄기 전에는 맡긴다. */
export const autoCheck = () => readPref('practice.autoCheck') !== false

/** URL만으로 녹음을 시작하지 않는다. 탭을 떠나거나 다른 주소로 이동하면 시작 요청을 버린다. */
export function useRetryIntent() {
  const intent = useRef<{ target: string; repeat: boolean } | null>(null)
  useEffect(() => {
    const cancel = () => { intent.current = null }
    const navigate = (event: HashChangeEvent) => {
      if (new URL(event.newURL).hash !== intent.current?.target) cancel()
    }
    window.addEventListener('hashchange', navigate)
    window.addEventListener('pagehide', cancel)
    document.addEventListener('visibilitychange', cancel)
    return () => {
      window.removeEventListener('hashchange', navigate)
      window.removeEventListener('pagehide', cancel)
      document.removeEventListener('visibilitychange', cancel)
    }
  }, [])
  return {
    arm(event: MouseEvent) {
      intent.current = null
      if (!event.isTrusted || event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return
      const link = event.target instanceof Element && event.target.closest('a')
      if (link && link.hash.startsWith('#/practice/') && link.hash.endsWith('/mic')) {
        intent.current = { target: link.hash, repeat: link.hasAttribute('data-repeat') }
      }
    },
    consume() {
      const current = intent.current
      intent.current = null
      return !document.hidden && current?.target === location.hash ? current : null
    },
  }
}

export function useScores(route: string, onRetry: (selection: Selection) => void) {
  const [choices, setChoices] = useState<Choice[]>([])
  const [selection, setSelection] = useState<Selection>({ score: example, part: selectPart(example) })
  const [pending, setPending] = useState(true)
  const [notice, setNotice] = useState('')
  const request = useRef<AbortController | null>(null)

  function load(row?: Choice) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    const signal = controller.signal
    const timer = setTimeout(() => {
      controller.abort()
      setPending(false)
      setNotice('악보를 불러오는 시간이 길어졌어요. 연결을 확인해 주세요.')
    }, 15000)
    signal.addEventListener('abort', () => clearTimeout(timer), { once: true })
    const listing = row ? Promise.resolve(null) : library(signal)
    return listing.then(async list => {
      signal.throwIfAborted()
      const target = list && /^practice\/([a-f0-9]{32})(?:\/(\d+)\/(\d+)\/(\d+(?:\.\d+)?)\/mic)?$/.exec(route)
      const direct = target && (list?.choices.find(item => item.id === target[1]) ?? { id: target[1]!, title: '', kind: '이전 악보' })
      if (list) setChoices(list.choices)
      const next = await loadSelection(row ?? direct ?? list?.selected ?? example, signal, direct ? undefined : list?.recent)
      signal.throwIfAborted()
      if (direct && !direct.title && list) setChoices([next.score, ...list.choices])
      if (target?.[2]) {
        next.part = selectPart(next.score, Number(target[2]), Number(target[3]), Number(target[4]))
        onRetry(next)
      }
      setSelection(next)
      setNotice('')
    }).catch(() => {
      if (!controller.signal.aborted) setNotice('악보를 불러오지 못했어요. PC 서버 연결을 확인해 주세요.')
    }).finally(() => {
      clearTimeout(timer)
      if (!controller.signal.aborted) setPending(false)
    })
  }

  const loadRoute = useEffectEvent(() => load())
  useEffect(() => {
    void loadRoute()
    return () => request.current?.abort()
  }, [])
  return { choices, selection, pending, notice, load: (row?: Choice) => { setPending(true); return load(row) }, setSelection }
}

export function useSession() {
  const [mode, setMode] = useState<Mode | null>(null)
  const [frame, setFrame] = useState<Frame | null>(null)
  const [message, setMessage] = useState('')
  const [takes, setTakes] = useState<Take[]>([])
  const [uploads, setUploads] = useState<Record<string, Upload>>({})
  const turn = useRef(0)
  async function send(take: Take, stillHere = () => false) {
    const previous = uploads[take.id]
    if (previous?.pending || previous?.result) return
    setUploads(all => ({ ...all, [take.id]: { pending: true } }))
    const outcome = await submitTake(take, previous?.requestId)
    setUploads(all => ({ ...all, [take.id]: outcome }))
    if (outcome.result && stillHere()) location.hash = outcome.result
  }
  const active = useRef<Session | null>(null)
  const [calibrating, setCalibrating] = useState(false)
  const calibration = useRef<AbortController | null>(null)
  const [devices, setDevices] = useState([{ deviceId: '', label: '기본 마이크' }])

  async function start(selection: Selection, mode: Mode, options: Options, file?: File) {
    if (active.current || calibration.current) return
    turn.current++
    setMode(mode)
    setMessage('')
    let session: Session
    let animation = 0
    let started = false
    const end = async (reason = '') => {
      if (active.current !== session) return
      active.current = null
      cancelAnimationFrame(animation)
      const from = location.hash
      const ended = turn.current
      try {
        const capture = await session.close()
        const recording = capture?.file ?? (started ? file : undefined)
        if (recording?.size) {
          const id = newId()
          const take: Take = { file: recording, id, selection, mode: file ? 'file' : 'mic', startSeconds: capture?.startSeconds ?? options.offset, laps: capture?.laps }
          setTakes(previous => [take, ...previous])
          if (!reason && capture?.heard && selection.score.id && autoCheck()) void send(take, () => turn.current === ended && !document.hidden && location.hash === from)
        }
        setMessage(capture && !capture.file.size ? '녹음된 소리가 없어요. 마이크를 확인해 주세요.' : reason)
      } catch (error) {
        setMessage(describe(error))
      } finally {
        setMode(null)
        setFrame(null)
      }
    }
    const draw = () => {
      if (active.current !== session) return
      try {
        const next = session.frame()
        if (!next) { void end(); return }
        setFrame(next)
        animation = requestAnimationFrame(draw)
      } catch (error) { void end(describe(error)) }
    }
    try {
      session = new Session(selection, mode, options, reason => { void end(reason) })
      active.current = session
      stop.current = end
    } catch (error) {
      setMode(null)
      setMessage(describe(error))
      return
    }
    try {
      await session.begin(file)
      if (active.current === session) {
        started = true
        remember(selection)
        draw()
      }
    } catch (error) { await end(describe(error)) }
  }

  const stop = useRef<(reason?: string) => Promise<void>>(async () => undefined)
  function refreshDevices() {
    void listMicrophones().then(setDevices).catch(() => setMessage('마이크 목록을 불러오지 못했어요.'))
  }
  async function adjust(kind: CalibrationKind | 'reset') {
    if (active.current || calibration.current) return
    turn.current++
    const controller = new AbortController()
    calibration.current = controller
    setCalibrating(true)
    setMessage('마이크를 연결하고 있어요.')
    try {
      if (typeof AudioContext === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
        throw new Error('보정하려면 마이크를 지원하는 브라우저에서 HTTPS 또는 localhost로 열어 주세요.')
      }
      if (kind === 'reset') {
        await resetCalibration(controller.signal)
        setMessage('이 기기의 보정값을 지웠어요.')
      } else setMessage(await calibrate(kind, controller.signal, setMessage))
      refreshDevices()
    } catch (error) { setMessage(describe(error)) }
    finally {
      calibration.current = null
      setCalibrating(false)
    }
  }

  useEffect(() => {
    const leave = () => {
      calibration.current?.abort()
      void stop.current('화면 전환으로 연습을 멈췄어요.')
    }
    const hidden = () => { if (document.hidden) leave() }
    window.addEventListener('pagehide', leave)
    window.addEventListener('hashchange', leave)
    document.addEventListener('visibilitychange', hidden)
    return () => {
      window.removeEventListener('pagehide', leave)
      window.removeEventListener('hashchange', leave)
      document.removeEventListener('visibilitychange', hidden)
      leave()
    }
  }, [])

  const unsaved = mode === 'mic' || takes.some(take => take.mode === 'mic')
  useEffect(() => {
    if (!unsaved) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault() }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [unsaved])

  return {
    mode, frame, message, takes, uploads, send, start, stop: () => void stop.current(),
    remove: (take: Take) => setTakes(previous => previous.filter(row => row !== take)),
    adjust, calibrating, devices, refreshDevices, cancel: () => calibration.current?.abort(),
  }
}

export function useTake(take: Take) {
  const player = useRef<HTMLAudioElement>(null)
  const download = useRef<HTMLAnchorElement>(null)
  useEffect(() => {
    const object = URL.createObjectURL(take.file)
    if (player.current) player.current.src = object
    if (download.current) download.current.href = object
    return () => {
      URL.revokeObjectURL(object)
    }
  }, [take])
  return { player, download }
}
