import { ref, watch, type Ref } from 'vue'
import { api } from '@/api/client'
import type { FinishResult, WorkSessionInfo } from '@/api/types'
import { useTimedPref } from './useTimedPref'
import { useActiveTime } from './useActiveTime'

/**
 * Tracks one sitting at a problem.
 * - Opens (or resumes) the backend session when the problem loads.
 * - Active time is counted by useActiveTime (shared with the LLD workspace): only while the
 *   tab is visible, sent every 30 s, when the tab is hidden and when the page closes.
 *   Time is only sent while the session is in progress.
 * - finish() scores the session; the next activity opens a fresh one.
 */
export function useWorkSession(slug: Ref<string>) {
  const session = ref<WorkSessionInfo | null>(null)
  const finished = ref<FinishResult | null>(null)
  const finishing = ref(false)
  const error = ref<string | null>(null)

  const time = useActiveTime(
    () => (session.value && session.value.status === 'in_progress' ? `/api/sessions/${session.value.id}/heartbeat` : null),
    async (seconds) => {
      const s = session.value
      if (!s) return false
      try {
        const r = await api.heartbeat(s.id, seconds)
        if (session.value?.id === s.id) session.value.active_seconds = r.active_seconds
        return true
      } catch {
        return false // kept and retried on the next tick
      }
    },
  )

  const timedPref = useTimedPref()

  /** Switch the timer on for the open attempt (counts from now). */
  async function startTimer() {
    const s = session.value
    if (!s || s.timed) return
    try {
      session.value = { ...(await api.startTimer(s.id)) }
    } catch (e) {
      error.value = (e as Error).message
    }
  }

  async function open() {
    error.value = null
    try {
      session.value = await api.openSession(slug.value, timedPref.value)
    } catch (e) {
      error.value = (e as Error).message
    }
  }

  async function refresh() {
    // After a submit: picks up failed_submissions / has_passing_submit.
    if (!finished.value) await open()
  }

  async function finish(outcome: 'solved' | 'gave_up', confidence?: number) {
    if (!session.value || finishing.value) return
    finishing.value = true
    error.value = null
    try {
      await time.flush()
      finished.value = await api.finish(session.value.id, outcome, confidence)
      session.value = { ...session.value, status: outcome }
    } catch (e) {
      error.value = (e as Error).message
    } finally {
      finishing.value = false
    }
  }

  /** Start another attempt after a finished one. */
  async function restart() {
    finished.value = null
    time.reset()
    await open()
  }

  watch(
    slug,
    async (s, prev) => {
      if (prev) await time.flush() // credit the previous problem before switching
      finished.value = null
      session.value = null
      time.reset()
      if (s) await open()
    },
    { immediate: true },
  )

  return { session, finished, finishing, error, finish, refresh, restart, startTimer }
}
