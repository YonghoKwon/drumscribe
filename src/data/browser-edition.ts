import type { TempoRequest } from './tempo'

export type Pdf = { id: string; title: string; bpm: number; bars: number; checks: { bar: number; reasons: string[] }[] }
export type BrowserEdition = {
  request: TempoRequest
  readPdf: (file: File, progress: (text: string) => void) => Promise<Pdf>
  forgetPdf: (id: string) => void
  cancelPdf: () => void
  drawPdf: (id: string, host: HTMLElement) => Promise<void>
}

export async function browserEdition(): Promise<BrowserEdition> {
  const source = document.querySelector<HTMLMetaElement>('meta[name="edition"]')?.content
  if (!source || !/^edition\.mjs\?v=[a-f0-9]+$/.test(source)) throw new Error('웹 분석 도구의 주소를 찾지 못했어요.')
  const url = new URL(source, document.baseURI).href
  return await import(url) as BrowserEdition
}
