import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, nextTick, ref } from 'vue'
import { api } from '@/api/client'
import { draftKey, pickCode, useCodeDraft } from './useCodeDraft'

const STARTER = 'class Solution:\n    pass\n'
const none = { last_code: null, code_saved_at: null }

describe('pickCode', () => {
  it('uses the starter when nothing was saved', () => {
    expect(pickCode(null, null, none, STARTER)).toBe(STARTER)
  })
  it('uses the database copy when this browser has none (another browser, cleared storage)', () => {
    expect(pickCode(null, null, { last_code: 'db', code_saved_at: '2026-12-05T10:00:00+00:00' }, STARTER)).toBe('db')
  })
  it('picks the newer of the two copies', () => {
    const saved = { last_code: 'db', code_saved_at: '2026-12-05T10:00:00+00:00' }
    const t = Date.parse(saved.code_saved_at)
    expect(pickCode('local', t + 1000, saved, STARTER)).toBe('local')
    expect(pickCode('local', t - 1000, saved, STARTER)).toBe('db')
  })
  it('keeps an old untimed browser draft (the behaviour before drafts had times)', () => {
    expect(pickCode('local', null, { last_code: 'db', code_saved_at: '2026-12-05T10:00:00+00:00' }, STARTER)).toBe('local')
  })
})

describe('useCodeDraft', () => {
  let save: ReturnType<typeof vi.spyOn>
  beforeEach(() => {
    vi.useFakeTimers()
    localStorage.clear()
    save = vi.spyOn(api, 'saveCode').mockResolvedValue({ code_saved_at: '2026-12-05T10:00:00+00:00' })
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  function editor() {
    const code = ref('')
    let draft!: ReturnType<typeof useCodeDraft>
    const wrapper = mount(defineComponent({ setup: () => ((draft = useCodeDraft(code)), () => null) }))
    return { code, draft: () => draft, wrapper }
  }

  it('never sends untouched starter code, so opening a problem does not mark it attempted', async () => {
    const { draft, wrapper } = editor()
    draft().load('p', 'python', STARTER, none)
    await nextTick()
    vi.advanceTimersByTime(5000)
    wrapper.unmount()
    expect(save).not.toHaveBeenCalled()
  })

  it('saves to the browser, then the database, after you stop typing', async () => {
    const { code, draft } = editor()
    draft().load('p', 'python', STARTER, none)
    code.value = 'mine'
    await nextTick()
    vi.advanceTimersByTime(300)
    expect(localStorage.getItem(draftKey('p', 'python'))).toBe('mine')
    expect(save).not.toHaveBeenCalled()
    vi.advanceTimersByTime(1200)
    expect(save).toHaveBeenCalledWith('p', 'mine', false)
  })

  it('writes the last keystrokes at once when you leave the page', async () => {
    const { code, draft, wrapper } = editor()
    draft().load('p', 'python', STARTER, none)
    code.value = 'typed just now'
    await nextTick()
    wrapper.unmount() // before any timer fired
    expect(localStorage.getItem(draftKey('p', 'python'))).toBe('typed just now')
    expect(save).toHaveBeenCalledWith('p', 'typed just now', true)
  })

  it("switching problems saves the old problem's code under the old problem", async () => {
    const { code, draft } = editor()
    draft().load('a', 'python', STARTER, none)
    code.value = 'code for a'
    await nextTick()
    draft().load('b', 'python', STARTER, none)
    await nextTick()
    vi.advanceTimersByTime(5000)
    expect(localStorage.getItem(draftKey('a', 'python'))).toBe('code for a')
    expect(save).toHaveBeenCalledWith('a', 'code for a', true)
    expect(save).not.toHaveBeenCalledWith('b', 'code for a', expect.anything())
    expect(code.value).toBe(STARTER)
  })

  it('does not resend code the database already has', async () => {
    const { draft, wrapper } = editor()
    draft().load('p', 'python', STARTER, { last_code: 'db', code_saved_at: '2026-12-05T10:00:00+00:00' })
    await nextTick()
    vi.advanceTimersByTime(5000)
    wrapper.unmount()
    expect(save).not.toHaveBeenCalled()
  })
})
