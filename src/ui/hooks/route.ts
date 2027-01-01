import { useSyncExternalStore } from 'react'

const watch = (tell: () => void) => {
  addEventListener('hashchange', tell)
  return () => removeEventListener('hashchange', tell)
}
export const useRoute = () => useSyncExternalStore(watch, () => location.hash.replace(/^#\/?/, '') || 'practice')
