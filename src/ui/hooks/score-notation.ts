import { useEffect, useRef, useState } from 'react'
import { notationXml } from '../../data/scores'
import { useScoreRead } from './scores'

type Renderer = {
  load: (xml: Document) => Promise<void>; render: () => void; Zoom: number
  EngravingRules: { PercussionOneLineCutoff: number }
}
type ScoreWindow = Window & {
  opensheetmusicdisplay?: { OpenSheetMusicDisplay: new (node: HTMLElement, options: object) => Renderer }
  readGhostCells?: (xml: Document) => Set<string>
  drawGhostParentheses?: (renderer: Renderer, holder: HTMLElement, marks: Set<string>) => void
}

function script(path: string) {
  return new Promise<void>((resolve, reject) => {
    const node = document.createElement('script')
    node.src = path
    node.addEventListener('load', () => resolve(), { once: true })
    node.addEventListener('error', () => { node.remove(); reject(new Error('악보 그리기 도구를 불러오지 못했어요.')) }, { once: true })
    document.head.append(node)
  })
}

let rendererScript: Promise<void> | undefined
let ghostScript: Promise<void> | undefined
async function rendererTools() {
  const browser = window as ScoreWindow
  if (!browser.opensheetmusicdisplay) rendererScript ??= script('/vendor/opensheetmusicdisplay.min.js').catch((error: unknown) => {
    rendererScript = undefined
    throw error
  })
  if (!browser.readGhostCells) ghostScript ??= script('/ghost-notes.js?v=round-t1').catch((error: unknown) => {
    ghostScript = undefined
    throw error
  })
  await Promise.all([rendererScript, ghostScript])
  if (!browser.opensheetmusicdisplay) throw new Error('악보 그리기 도구를 불러오지 못했어요.')
  return { Renderer: browser.opensheetmusicdisplay.OpenSheetMusicDisplay, readGhostCells: browser.readGhostCells, drawGhostParentheses: browser.drawGhostParentheses }
}

export function useScoreNotation(path: string, from: number, through: number, hideGeneratedLegend: boolean) {
  const { value, error, reload } = useScoreRead(notationXml, path)
  const holder = useRef<HTMLDivElement>(null)
  const [attempt, setAttempt] = useState(0)
  const [result, setResult] = useState<{ value: string; path: string; from: number; through: number; attempt: number; hideGeneratedLegend: boolean; error?: string }>()

  useEffect(() => {
    const container = holder.current
    if (!container || !value) return
    const host = document.createElement('div')
    container.append(host)
    const current = { value, path, from, through, attempt, hideGeneratedLegend }
    let stopped = false
    let resize: ResizeObserver | undefined
    void rendererTools().then(async ({ Renderer, readGhostCells, drawGhostParentheses }) => {
      if (stopped) return
      const xml = new DOMParser().parseFromString(value, 'application/xml')
      if (xml.querySelector('parsererror') || !xml.querySelector('part > measure')) throw new Error('음표를 읽을 수 없어요.')
      if (hideGeneratedLegend) {
        for (const words of xml.querySelectorAll('part > measure:first-of-type > direction > direction-type > words[font-size="8"]')) {
          if (words.getAttributeNS('http://www.w3.org/XML/1998/namespace', 'space') !== 'preserve') continue
          const type = words.parentElement
          const direction = type?.parentElement
          words.remove()
          if (!type?.childElementCount) type?.remove()
          if (!direction?.childElementCount) direction?.remove()
        }
      }
      const renderer = new Renderer(host, {
        autoResize: false, backend: 'svg', drawTitle: false, drawPartNames: false, drawCredits: false, drawComposer: false,
        drawFromMeasureNumber: from, drawUpToMeasureNumber: through, drawMeasureNumbers: true,
      })
      renderer.EngravingRules.PercussionOneLineCutoff = 0
      await renderer.load(xml)
      if (stopped) return
      const ghosts = readGhostCells?.(xml)
      let width = 0
      const draw = () => {
        const next = container.clientWidth
        if (stopped || next <= 0 || width === next) return
        width = next
        try {
          renderer.Zoom = next < 440 ? 0.72 : 0.9
          renderer.render()
          if (ghosts) drawGhostParentheses?.(renderer, host, ghosts)
          setResult(current)
        } catch { setResult({ ...current, error: '악보를 그리지 못했어요.' }) }
      }
      resize = new ResizeObserver(draw)
      resize.observe(container)
      draw()
    }).catch((error: unknown) => {
      if (!stopped) setResult({ ...current, error: error instanceof Error ? error.message : '악보를 그리지 못했어요.' })
    })
    return () => { stopped = true; resize?.disconnect(); host.remove() }
  }, [value, path, from, through, attempt, hideGeneratedLegend])

  const ready = result?.value === value && result?.path === path && result?.from === from && result?.through === through && result?.attempt === attempt && result?.hideGeneratedLegend === hideGeneratedLegend
  return { holder, ready, error: error || (ready ? result?.error : undefined), retry: () => error ? reload() : setAttempt(value => value + 1) }
}
