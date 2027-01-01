/** 치는 동안 화면이 꺼지지 않게 한다. 돌려준 함수를 부르면 풀린다. 지원하지 않으면 아무 일도 하지 않는다. */
export function keepAwake(): () => void {
  let done = false
  let held: WakeLockSentinel | undefined
  const release = (lock?: WakeLockSentinel) => void lock?.release().catch(() => undefined)
  void navigator.wakeLock?.request('screen').then(lock => {
    if (done) release(lock)
    else held = lock
  }).catch(() => undefined)
  return () => {
    done = true
    release(held)
    held = undefined
  }
}
