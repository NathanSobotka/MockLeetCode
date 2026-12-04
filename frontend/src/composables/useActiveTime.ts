import { onBeforeUnmount, onMounted } from 'vue'

export const ACTIVE_FLUSH_MS = 30_000

/**
 * Counts time only while the tab is visible and reports it in whole seconds:
 * every 30 s, when the tab is hidden, and when the page closes (via sendBeacon,
 * which survives the page unloading). Same rules as the coding workspace.
 *
 * `target()` returns the heartbeat URL, or null when nothing should be counted
 * (no session yet, or the session is finished). `send` does a normal request
 * and returns false on failure so the seconds are kept for the next try.
 */
export function useActiveTime(target: () => string | null, send: (seconds: number) => Promise<boolean>) {
  let visibleSince: number | null = null
  let pendingMs = 0
  let timer: ReturnType<typeof setInterval> | undefined

  function collect() {
    if (visibleSince !== null) {
      const now = Date.now()
      pendingMs += now - visibleSince
      visibleSince = now
    }
  }

  async function flush(beacon = false) {
    collect()
    const url = target()
    const seconds = Math.floor(pendingMs / 1000)
    if (!url) {
      pendingMs = 0
      return
    }
    if (seconds <= 0) return
    pendingMs -= seconds * 1000
    if (beacon && navigator.sendBeacon) {
      navigator.sendBeacon(url, new Blob([JSON.stringify({ seconds })], { type: 'application/json' }))
      return
    }
    if (!(await send(seconds))) pendingMs += seconds * 1000
  }

  function onVisibility() {
    if (document.visibilityState === 'visible') {
      visibleSince = Date.now()
    } else {
      collect()
      visibleSince = null
      flush(true)
    }
  }
  const onPageHide = () => flush(true)

  onMounted(() => {
    if (document.visibilityState === 'visible') visibleSince = Date.now()
    document.addEventListener('visibilitychange', onVisibility)
    window.addEventListener('pagehide', onPageHide)
    timer = setInterval(() => flush(), ACTIVE_FLUSH_MS)
  })
  onBeforeUnmount(() => {
    clearInterval(timer)
    document.removeEventListener('visibilitychange', onVisibility)
    window.removeEventListener('pagehide', onPageHide)
    flush(true)
  })

  /** Reset the clock (e.g. when a new session starts) without sending. */
  function reset() {
    pendingMs = 0
    visibleSince = document.visibilityState === 'visible' ? Date.now() : null
  }

  return { flush, reset }
}
