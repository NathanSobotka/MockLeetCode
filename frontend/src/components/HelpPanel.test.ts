import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '@/api/client'
import type { HelpState } from '@/api/types'
import HelpPanel from './HelpPanel.vue'

const state = (level: number, n = level * 2): HelpState => ({
  level,
  max_level: 5,
  level_names: {},
  solution_confirmed: level === 5,
  messages: Array.from({ length: n }, (_, i) => ({
    id: i + 1,
    role: i % 2 ? 'assistant' : 'user',
    level,
    content: `msg ${i}`,
    created_at: '',
  })),
})

describe('HelpPanel', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    Element.prototype.scrollTo = () => {}
  })

  it('starts at level 0 and offers level 1', async () => {
    vi.spyOn(api, 'help').mockResolvedValue(state(0))
    const w = mount(HelpPanel, { props: { sessionId: 7, code: 'x', finished: false } })
    await flushPromises()
    expect(w.find('button.next').text()).toContain('Get level 1 help')
    expect(w.find('.ask').exists()).toBe(false) // no free-form chat before help starts
  })

  it('sends the current code when asking for the next level', async () => {
    vi.spyOn(api, 'help').mockResolvedValue(state(0))
    const next = vi.spyOn(api, 'helpNext').mockResolvedValue(state(1))
    const w = mount(HelpPanel, { props: { sessionId: 7, code: 'MY CODE', finished: false } })
    await flushPromises()
    await w.find('button.next').trigger('click')
    await flushPromises()
    expect(next).toHaveBeenCalledWith(7, 'MY CODE', false)
    expect(w.findAll('.msg')).toHaveLength(2)
    expect(w.emitted('levelChanged')?.[0]).toEqual([1])
  })

  it('asks for confirmation before the full solution', async () => {
    vi.spyOn(api, 'help').mockResolvedValue(state(4))
    const err = new ApiError(409, 'Level 5 shows the full solution. Confirm to continue.')
    err.code = 'confirm_required'
    const next = vi.spyOn(api, 'helpNext').mockRejectedValueOnce(err).mockResolvedValueOnce(state(5))
    const w = mount(HelpPanel, { props: { sessionId: 7, code: '', finished: false } })
    await flushPromises()
    await w.find('button.next').trigger('click')
    await flushPromises()
    expect(w.find('.confirm').exists()).toBe(true)
    expect(w.find('.error-box').exists()).toBe(false)
    await w.find('.confirm button.danger').trigger('click')
    await flushPromises()
    expect(next).toHaveBeenLastCalledWith(7, '', true)
    expect(w.find('button.next').exists()).toBe(false) // nothing beyond level 5
  })

  it('shows a readable error when AI is not configured', async () => {
    vi.spyOn(api, 'help').mockResolvedValue(state(0))
    vi.spyOn(api, 'helpNext').mockRejectedValue(new ApiError(503, 'No Claude API credentials found.'))
    const w = mount(HelpPanel, { props: { sessionId: 7, code: '', finished: false } })
    await flushPromises()
    await w.find('button.next').trigger('click')
    await flushPromises()
    expect(w.find('.error-box').text()).toContain('No Claude API credentials')
  })

  it('is read-only on a finished attempt', async () => {
    vi.spyOn(api, 'help').mockResolvedValue(state(2))
    const w = mount(HelpPanel, { props: { sessionId: 7, code: '', finished: true } })
    await flushPromises()
    expect(w.find('button.next').exists()).toBe(false)
    expect(w.text()).toContain('This attempt is finished')
  })
})
