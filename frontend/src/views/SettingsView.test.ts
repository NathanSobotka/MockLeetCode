import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '@/api/client'
import type { LlmStatus } from '@/api/types'
import { mountPage } from '@/test/mountPage'
import SettingsView from './SettingsView.vue'

const PROVIDERS: LlmStatus['providers'] = [
  { key: 'anthropic', label: 'Claude (Anthropic)', configured: true, key_env: 'ANTHROPIC_API_KEY', key_url: 'https://k/a', default_model: 'claude-sonnet-5-5', free_tier: false },
  { key: 'openai', label: 'OpenAI', configured: false, key_env: 'OPENAI_API_KEY', key_url: 'https://k/o', default_model: null, free_tier: false },
  { key: 'gemini', label: 'Google Gemini', configured: true, key_env: 'GEMINI_API_KEY', key_url: 'https://k/g', default_model: 'gemini-3.8-flash', free_tier: true },
  { key: 'openai_compatible', label: 'OpenAI-compatible service', configured: false, key_env: 'OPENAI_COMPATIBLE_API_KEY', key_url: '', default_model: null, free_tier: true },
]
const status = (over: Partial<LlmStatus> = {}): LlmStatus => ({
  provider: 'anthropic', model: 'claude-sonnet-5-5', key_configured: true, providers: PROVIDERS, test_mode: false, ...over,
})

describe('SettingsView', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(api, 'llmStatus').mockResolvedValue(status())
  })

  it('shows the AI in use and marks which providers have a key, without any key value', async () => {
    const { w } = await mountPage(SettingsView, '/settings')
    await flushPromises()
    expect(w.get('[data-testid=in-use]').text()).toBe('Claude (Anthropic) · claude-sonnet-5-5')
    const radios = w.findAll('[role=radio]')
    expect(radios.map((r) => r.attributes('aria-checked'))).toEqual(['true', 'false', 'false', 'false'])
    expect(radios[1].text()).toContain('NO KEY')
    expect(radios[2].text()).toContain('KEY SET')
    expect(radios[2].text()).toContain('FREE TIER')
    expect((w.get('#model').element as HTMLInputElement).value).toBe('claude-sonnet-5-5')
  })

  it('picking a provider fills its default model; one without a key shows the .env steps', async () => {
    const { w } = await mountPage(SettingsView, '/settings')
    await flushPromises()
    await w.get('#prov-gemini').trigger('click')
    expect((w.get('#model').element as HTMLInputElement).value).toBe('gemini-3.8-flash')
    expect(w.find('.setup').exists()).toBe(false)
    await w.get('#prov-openai_compatible').trigger('click')
    expect(w.get('.setup pre').text()).toContain('OPENAI_COMPATIBLE_API_KEY=your-key-here')
    expect(w.get('.setup pre').text()).toContain('OPENAI_COMPATIBLE_BASE_URL=')
    expect(w.findAll('.actions button')[0].attributes('disabled')).toBeDefined() // no key, no model
  })

  it('arrow keys move the radio choice', async () => {
    const { w } = await mountPage(SettingsView, '/settings')
    await flushPromises()
    await w.get('#prov-anthropic').trigger('keydown', { key: 'ArrowDown' })
    expect(w.get('#prov-openai').attributes('aria-checked')).toBe('true')
    await w.get('#prov-openai').trigger('keydown', { key: 'ArrowUp' })
    await w.get('#prov-anthropic').trigger('keydown', { key: 'ArrowUp' })
    expect(w.get('#prov-openai_compatible').attributes('aria-checked')).toBe('true')
  })

  it('saves provider + model, tests the connection, loads models and reports errors', async () => {
    const choose = vi.spyOn(api, 'llmChoose').mockResolvedValue(status({ provider: 'gemini', model: 'gemini-x' }))
    const test = vi.spyOn(api, 'llmTest').mockRejectedValueOnce(new ApiError(429, 'Gemini rate limit was hit.'))
    vi.spyOn(api, 'llmModels').mockResolvedValue({ provider: 'gemini', models: ['gemini-x', 'gemini-y'] })
    const { w } = await mountPage(SettingsView, '/settings')
    await flushPromises()
    await w.get('#prov-gemini').trigger('click')
    await w.get('#model').setValue('gemini-x')

    await w.findAll('.model-row button')[0].trigger('click')
    await flushPromises()
    expect(w.findAll('#model-list option').map((o) => o.attributes('value'))).toEqual(['gemini-x', 'gemini-y'])

    const [saveBtn, testBtn] = w.findAll('.actions button')
    await testBtn.trigger('click')
    await flushPromises()
    expect(test).toHaveBeenCalledWith('gemini', 'gemini-x')
    expect(w.get('.msg').text()).toBe('Gemini rate limit was hit.')

    await saveBtn.trigger('click')
    await flushPromises()
    expect(choose).toHaveBeenCalledWith('gemini', 'gemini-x')
    expect(w.get('[data-testid=in-use]').text()).toBe('Google Gemini · gemini-x')
    expect(w.get('.msg').text()).toContain('Saved')
  })

  it('warns when the backend runs the offline fake AI', async () => {
    vi.spyOn(api, 'llmStatus').mockResolvedValue(status({ provider: 'fake', model: 'offline-fake', test_mode: true }))
    const { w } = await mountPage(SettingsView, '/settings')
    await flushPromises()
    expect(w.get('[data-testid=in-use]').text()).toBe('OFFLINE FAKE AI (TEST MODE)')
    expect(w.text()).toContain('LLM_PROVIDER=fake is set')
  })
})
