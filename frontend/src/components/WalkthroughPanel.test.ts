import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '@/api/client'
import type { WalkthroughState } from '@/api/types'
import WalkthroughPanel from './WalkthroughPanel.vue'

const STEPS = [
  { key: 'understand', title: 'Understand the problem' },
  { key: 'by_hand', title: 'Solve an example by hand' },
  { key: 'code', title: 'Write the code' },
]

function st(over: Partial<WalkthroughState> = {}): WalkthroughState {
  return {
    available: true,
    started: true,
    step: 1,
    total: 3,
    finished: false,
    step_done: false,
    steps: STEPS,
    messages: [
      { id: 1, role: 'user', step: 1, content: 'Please start the walkthrough with step 1.', created_at: '' },
      { id: 2, role: 'assistant', step: 1, content: 'Restate the **problem**.', created_at: '' },
    ],
    ...over,
  }
}

const button = (w: ReturnType<typeof mount>, text: string) => w.findAll('button').find((b) => b.text().includes(text))!

describe('WalkthroughPanel', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    Element.prototype.scrollTo = () => {}
  })

  it('is locked until the attempt is given up', async () => {
    vi.spyOn(api, 'walkthrough').mockResolvedValue(st({ available: false, started: false, messages: [] }))
    const w = mount(WalkthroughPanel, { props: { sessionId: 1 } })
    await flushPromises()
    expect(w.text()).toContain('opens after you give up')
    expect(w.find('button').exists()).toBe(false)
  })

  it('shows the plan, then starts with the current code', async () => {
    vi.spyOn(api, 'walkthrough').mockResolvedValue(st({ started: false, step: 0, messages: [] }))
    const action = vi.spyOn(api, 'walkAction').mockResolvedValue(st())
    const w = mount(WalkthroughPanel, { props: { sessionId: 7, code: 'CODE' } })
    await flushPromises()
    expect(w.findAll('.plan li')).toHaveLength(3)
    expect(w.text()).toContain("doesn't change it")
    await button(w, 'Start the walkthrough').trigger('click')
    await flushPromises()
    expect(action).toHaveBeenCalledWith(7, 'start', { message: undefined, code: 'CODE' }, false)
    expect(w.find('.stepper li.current').text()).toContain('Understand the problem')
    expect(w.find('.divider').text()).toContain('Step 1')
    expect(w.find('.msg.assistant').html()).toContain('<strong>problem</strong>')
  })

  it('highlights Next step only when the coach marks the step done', async () => {
    vi.spyOn(api, 'walkthrough').mockResolvedValue(st())
    const w = mount(WalkthroughPanel, { props: { sessionId: 1 } })
    await flushPromises()
    expect(button(w, 'Next step').classes()).not.toContain('primary')
    vi.spyOn(api, 'walkAction').mockResolvedValue(st({ step_done: true }))
    await w.find('textarea').setValue('my answer')
    await w.find('textarea').trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(button(w, 'Next step').classes()).toContain('primary')
    expect(w.text()).toContain('Step complete ✓')
  })

  it('stuck and next call the right actions; lld targets the LLD API', async () => {
    vi.spyOn(api, 'walkthrough').mockResolvedValue(st({ step: 3 }))
    const action = vi.spyOn(api, 'walkAction').mockResolvedValue(st({ step: 4, finished: true }))
    const w = mount(WalkthroughPanel, { props: { sessionId: 2, lld: true } })
    await flushPromises()
    expect(w.findAll('.stepper li.done')).toHaveLength(2)
    await button(w, "I'm stuck").trigger('click')
    await flushPromises()
    expect(action).toHaveBeenLastCalledWith(2, 'stuck', { message: undefined, code: undefined }, true)
    expect(w.text()).toContain('Walkthrough complete')
    expect(w.find('textarea').exists()).toBe(false)
  })

  it('gives the answer back when the AI call fails', async () => {
    vi.spyOn(api, 'walkthrough').mockResolvedValue(st())
    vi.spyOn(api, 'walkAction').mockRejectedValue(new ApiError(503, 'AI is unavailable'))
    const w = mount(WalkthroughPanel, { props: { sessionId: 1 } })
    await flushPromises()
    await w.find('textarea').setValue('my answer')
    await button(w, 'Send').trigger('click')
    await flushPromises()
    expect((w.find('textarea').element as HTMLTextAreaElement).value).toBe('my answer')
    expect(w.find('.error-box').text()).toContain('unavailable')
  })
})
