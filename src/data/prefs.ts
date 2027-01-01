/** 저장소를 못 쓰는 환경에서도 화면은 그대로 돌아간다. */
export function readPref(key: string): unknown {
  try {
    return JSON.parse(localStorage.getItem(`drumscribe.${key}`) ?? 'null')
  } catch {
    return null
  }
}
export function writePref(key: string, value: unknown): void {
  try {
    localStorage.setItem(`drumscribe.${key}`, JSON.stringify(value))
  } catch {
    return
  }
}
