import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '@/api/client'
import ChatPanel from './ChatPanel.vue'

describe('ChatPanel', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    Element.prototype.scrollTo = () => {}
  })

  it('sends the message with the current code and shows the reply', async () => {
    vi.spyOn(api, 'chat').mockResolvedValue({ open_mode: false, messages: [] })
    const send = vi.spyOn(api, 'sendChat').mockResolvedValue({
      open_mode: false,
      messages: [
        { id: 1, role: 'user', content: 'why?', created_at: '' },
        { id: 2, role: 'assistant', content: 'Look at **line 3**.', created_at: '' },
      ],
    })
    const w = mount(ChatPanel, { props: { sessionId: 4, code: 'CODE' } })
    await flushPromises()
    await w.find('textarea').setValue('why?')
    await w.find('textarea').trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(send).toHaveBeenCalledWith(4, 'why?', 'CODE')
    expect(w.findAll('.msg')).toHaveLength(2)
    expect(w.find('.msg.assistant').html()).toContain('<strong>line 3</strong>')
    expect((w.find('textarea').element as HTMLTextAreaElement).value).toBe('')
  })

  it('gives the message back when sending fails', async () => {
    vi.spyOn(api, 'chat').mockResolvedValue({ open_mode: false, messages: [] })
    vi.spyOn(api, 'sendChat').mockRejectedValue(new ApiError(503, 'No Claude API credentials found.'))
    const w = mount(ChatPanel, { props: { sessionId: 4, code: '' } })
    await flushPromises()
    await w.find('textarea').setValue('hello')
    await w.find('button').trigger('click')
    await flushPromises()
    expect((w.find('textarea').element as HTMLTextAreaElement).value).toBe('hello')
    expect(w.find('.error-box').text()).toContain('credentials')
    expect(w.findAll('.msg')).toHaveLength(0)
  })

  it('Shift+Enter does not send', async () => {
    vi.spyOn(api, 'chat').mockResolvedValue({ open_mode: false, messages: [] })
    const send = vi.spyOn(api, 'sendChat')
    const w = mount(ChatPanel, { props: { sessionId: 4, code: '' } })
    await flushPromises()
    await w.find('textarea').setValue('line one')
    await w.find('textarea').trigger('keydown', { key: 'Enter', shiftKey: true })
    expect(send).not.toHaveBeenCalled()
  })

  it('explains open mode after the attempt is finished', async () => {
    vi.spyOn(api, 'chat').mockResolvedValue({ open_mode: true, messages: [] })
    const w = mount(ChatPanel, { props: { sessionId: 4, code: '' } })
    await flushPromises()
    expect(w.text()).toContain('discuss solutions freely')
  })
})
