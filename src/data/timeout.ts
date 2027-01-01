export function timeout(signal: AbortSignal, ms: number) {
  if (typeof AbortSignal.timeout !== 'function') return signal
  const deadline = AbortSignal.timeout(ms)
  if (typeof AbortSignal.any === 'function') return AbortSignal.any([signal, deadline])
  const controller = new AbortController()
  const stop = () => controller.abort(signal.aborted ? signal.reason : deadline.reason)
  if (signal.aborted) stop()
  else {
    signal.addEventListener('abort', stop, { once: true, signal: controller.signal })
    deadline.addEventListener('abort', stop, { once: true, signal: controller.signal })
  }
  return controller.signal
}
