import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, ref } from 'vue'
import { api } from '@/api/client'
import type { WorkSessionInfo } from '@/api/types'
import { ACTIVE_FLUSH_MS } from './useActiveTime'
import { useTimedPref } from './useTimedPref'
import { useWorkSession } from './useWorkSession'

const open = (over: Partial<WorkSessionInfo> = {}): WorkSessionInfo => ({
  id: 7, status: 'in_progress', active_seconds: 0, failed_submissions: 0, max_help_level: 0, has_passing_submit: false, started_at: '', timed: false, timer_from_seconds: null, ...over,
})

function host() {
  let ws!: ReturnType<typeof useWorkSession>
  const w = mount(defineComponent({ setup() { ws = useWorkSession(ref('pair')); return () => null } }))
  return { w, ws: () => ws }
}

describe('useWorkSession', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.useFakeTimers()
  })
  afterEach(() => vi.useRealTimers())

  it('opens the session and sends active seconds every 30 s while in progress', async () => {
    vi.spyOn(api, 'openSession').mockResolvedValue(open())
    const beat = vi.spyOn(api, 'heartbeat').mockResolvedValue({ active_seconds: 30 } as never)
    const { ws } = host()
    await flushPromises()
    expect(ws().session.value?.id).toBe(7)
    await vi.advanceTimersByTimeAsync(ACTIVE_FLUSH_MS)
    expect(beat).toHaveBeenCalledWith(7, 30)
    expect(ws().session.value?.active_seconds).toBe(30)
  })

  it('flushes pending time before finishing, then stops counting', async () => {
    vi.spyOn(api, 'openSession').mockResolvedValue(open())
    const beat = vi.spyOn(api, 'heartbeat').mockResolvedValue({ active_seconds: 12 } as never)
    const fin = vi.spyOn(api, 'finish').mockResolvedValue({ status: 'gave_up' } as never)
    const { ws } = host()
    await flushPromises()
    await vi.advanceTimersByTimeAsync(12_000)
    await ws().finish('gave_up')
    expect(beat).toHaveBeenCalledWith(7, 12)
    expect(beat.mock.invocationCallOrder[0]).toBeLessThan(fin.mock.invocationCallOrder[0])
    expect(ws().session.value?.status).toBe('gave_up')
    beat.mockClear()
    await vi.advanceTimersByTimeAsync(ACTIVE_FLUSH_MS)
    expect(beat).not.toHaveBeenCalled() // finished sessions don't collect time
  })

  it('keeps the seconds when a heartbeat fails and retries them next tick', async () => {
    vi.spyOn(api, 'openSession').mockResolvedValue(open())
    const beat = vi.spyOn(api, 'heartbeat').mockRejectedValueOnce(new Error('down')).mockResolvedValue({ active_seconds: 60 } as never)
    host()
    await flushPromises()
    await vi.advanceTimersByTimeAsync(ACTIVE_FLUSH_MS)
    await vi.advanceTimersByTimeAsync(ACTIVE_FLUSH_MS)
    expect(beat).toHaveBeenNthCalledWith(1, 7, 30)
    expect(beat).toHaveBeenNthCalledWith(2, 7, 60)
  })

  it('opens new attempts with the timer preference and can start the timer later', async () => {
    useTimedPref().value = true
    const openSpy = vi.spyOn(api, 'openSession').mockResolvedValue(open())
    const start = vi.spyOn(api, 'startTimer').mockResolvedValue(open({ timed: true, timer_from_seconds: 90 }))
    const { ws } = host()
    await flushPromises()
    expect(openSpy).toHaveBeenCalledWith('pair', true)
    await ws().startTimer()
    expect(start).toHaveBeenCalledWith(7)
    expect(ws().session.value?.timer_from_seconds).toBe(90)
    await ws().startTimer() // already timed: no second request
    expect(start).toHaveBeenCalledTimes(1)
    useTimedPref().value = false
  })
})
