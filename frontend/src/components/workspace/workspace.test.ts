import { VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import type { ProblemDetail, RunResult } from '@/api/types'
import AiPanel from '@/components/AiPanel.vue'
import fx from '../../../visual/fixtures/workspace.json'
import SessionStrip from './SessionStrip.vue'
import SubmissionResult from './SubmissionResult.vue'
import TestsCard from './TestsCard.vue'

const F = fx as unknown as Record<string, unknown>
const problem = F['/api/problems/next-taller-building'] as ProblemDetail
const run = F['/api/problems/next-taller-building/run'] as RunResult
const submit = F['/api/problems/next-taller-building/submit'] as RunResult
const RouterLink = { props: ['to'], template: '<a :href="String(to)"><slot /></a>' }

function testsCard(props: Partial<{ result: RunResult | null; running: 'run' | 'submit' | null; customError: string | null }> = {}) {
  return mount(TestsCard, {
    props: { problem, result: null, running: null, error: null, customError: null, customText: 'heights = [1]', useCustom: false, ...props },
  })
}

describe('TestsCard', () => {
  it('lists the visible tests as not run before any run', () => {
    const w = testsCard()
    expect(w.text()).toContain('NOT RUN YET')
    expect(w.findAll('.trow')).toHaveLength(3)
    expect(w.find('.trow').text()).toContain('[3,1,4,2,2,5]')
  })

  it('shows PASS/FAIL per case and opens a case to show its output', async () => {
    const w = testsCard({ result: run })
    expect(w.text()).toContain('LAST RUN 2/3')
    const rows = w.findAll('.trow')
    expect(rows.map((r) => r.text().slice(-4))).toEqual(['PASS', 'PASS', 'FAIL'])
    expect(w.find('.detail').exists()).toBe(false)
    await rows[2].trigger('click')
    expect(rows[2].attributes('aria-expanded')).toBe('true')
    expect(w.find('.detail').text()).toContain('YOUR OUTPUT')
    expect(w.find('.detail').text()).toContain('[1,1,0]')
  })

  it('custom input toggles and its parse error opens the panel', async () => {
    const w = testsCard()
    expect(w.find('#custom-input').exists()).toBe(false)
    await w.setProps({ customError: 'Line 1: bad JSON' })
    expect(w.find('#custom-input').text()).toContain('bad JSON')
    await w.find('input[type=checkbox]').setValue(true)
    expect(w.emitted('update:useCustom')?.[0]).toEqual([true])
  })
})

describe('SubmissionResult', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(api, 'submissions').mockResolvedValue(F['/api/problems/next-taller-building/submissions'] as never)
  })
  function mountResult(result = submit) {
    return mount(SubmissionResult, {
      props: { problem, result, session: null, finished: null, finishing: false, sessionError: null },
      global: { plugins: [VueQueryPlugin], stubs: { RouterLink, ReviewPanel: true } },
    })
  }

  it('shows the verdict, counts, failing hidden case and past submissions', async () => {
    const w = mountResult()
    await flushPromises()
    expect(w.find('.vtitle').text()).toBe('WRONGANSWER.')
    expect(w.text()).toContain('12 of 14 tests passed')
    expect(w.text()).toContain('FAILING CASE · HIDDEN TEST 9')
    expect(w.find('.box.bad').text()).toContain('[1,1,0]')
    expect(w.findAll('.dots span')).toHaveLength(14)
    expect(w.text()).toContain('SUBMISSION #4')
    expect(w.findAll('.past .pill-row')).toHaveLength(4)
  })

  it('Fix code and Ask Claude why emit to the workspace', async () => {
    const w = mountResult()
    await w.findAll('.vbtns button')[0].trigger('click')
    await w.findAll('.vbtns button')[1].trigger('click')
    expect(w.emitted('fix')).toHaveLength(1)
    expect(w.emitted('askWhy')?.[0]).toEqual(['Why does my code fail on [4,4,7]?'])
  })

  it('an accepted submit shows the code review instead of a hint', () => {
    const w = mountResult({ ...submit, verdict: 'passed', passed: 14, failing_case: null })
    expect(w.find('.vtitle').text()).toBe('ACCEPTED.')
    expect(w.text()).toContain('CODE REVIEW')
    expect(w.findComponent({ name: 'ReviewPanel' }).exists()).toBe(true)
    expect(w.text()).not.toContain('Ask Claude why')
  })
})

describe('SessionStrip', () => {
  const session = { id: 7, status: 'in_progress' as const, active_seconds: 60, failed_submissions: 0, max_help_level: 0, has_passing_submit: true, started_at: '', timed: true, timer_from_seconds: 0 }
  it('asks for confidence after a passing submit and emits the choice', async () => {
    const w = mount(SessionStrip, { props: { session, finished: null, finishing: false, error: null }, global: { stubs: { RouterLink } } })
    const btns = w.findAll('button')
    expect(btns.map((b) => b.text())).toEqual(['Confident', 'Unsure', 'Not confident'])
    await btns[1].trigger('click')
    expect(w.emitted('finish')?.[0]).toEqual(['solved', 1])
  })
  it('renders nothing while the attempt is still open and unsolved', () => {
    const w = mount(SessionStrip, { props: { session: { ...session, has_passing_submit: false }, finished: null, finishing: false, error: null } })
    expect(w.find('.strip').exists()).toBe(false)
  })
})

describe('AiPanel', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    Element.prototype.scrollTo = () => {}
    vi.spyOn(api, 'chat').mockResolvedValue({ open_mode: false, messages: [] })
  })
  const base = { tab: 'chat' as const, helpRevealed: false, sessionId: 7, code: 'CODE', finished: false }

  it('Next hint only opens Need Help; it never asks for a level by itself', async () => {
    const help = vi.spyOn(api, 'helpNext' as never)
    const w = mount(AiPanel, { props: base })
    await flushPromises()
    const next = w.findAll('button').find((b) => b.text() === 'Next hint')!
    await next.trigger('click')
    expect(w.emitted('openHelp')).toHaveLength(1)
    expect(help).not.toHaveBeenCalled()
  })

  it('the failing-input pill sends that question to the tutor', async () => {
    const send = vi.spyOn(api, 'sendChat').mockResolvedValue({ open_mode: false, messages: [] })
    const w = mount(AiPanel, { props: { ...base, failingInput: '[4, 4, 7]' } })
    await flushPromises()
    await w.find('.why').trigger('click')
    await flushPromises()
    expect(send).toHaveBeenCalledWith(7, 'Why does my code fail on [4, 4, 7]?', 'CODE')
  })
})
