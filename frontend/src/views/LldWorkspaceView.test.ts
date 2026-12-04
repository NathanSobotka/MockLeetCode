import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '@/api/client'
import type { LldSessionState } from '@/api/types'
import LldWorkspaceView from './LldWorkspaceView.vue'

vi.mock('mermaid', () => ({ default: { initialize: vi.fn(), render: vi.fn(async () => ({ svg: '<svg/>' })) } }))

const stubs = {
  VueMonacoEditor: { template: '<div />' },
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}

const STAGES = ['clarify', 'classes', 'relationships', 'patterns', 'new_requirement'].map((key) => ({ key, goal: `goal of ${key}` }))

function sess(over: Partial<LldSessionState> = {}): LldSessionState {
  return {
    id: 5,
    status: 'in_progress',
    current_stage: 'clarify',
    stage_index: 0,
    active_seconds: 0,
    max_help_level: 0,
    question: { slug: 'parking-lot', title: 'Parking Garage', difficulty: 'easy', target_minutes: 45, prompt_md: 'Design a garage.', stages: STAGES, rubric_categories: [] },
    new_requirement_md: null,
    messages: [],
    result: null,
    reference_design_md: null,
    ...over,
  }
}

const btn = (w: ReturnType<typeof mount>, text: string) => w.findAll('button').find((b) => b.text().includes(text))

describe('LldWorkspaceView', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    localStorage.clear()
    Element.prototype.scrollTo = () => {}
  })

  it('runs an interview: answer, advance, finish with confidence, see the grade', async () => {
    vi.spyOn(api, 'lldOpen').mockResolvedValue(sess())
    const mount_ = () => mount(LldWorkspaceView, { props: { slug: 'parking-lot' }, global: { stubs } })
    const w = mount_()
    await flushPromises()
    expect(w.find('h1').text()).toBe('Parking Garage')
    expect(btn(w, 'Finish interview')!.attributes('disabled')).toBeDefined() // nothing answered yet
    expect(w.find('.twist').exists()).toBe(false)

    const answered = sess({
      messages: [
        { id: 1, stage: 'clarify', role: 'user', text: 'Sizes?', code: null, diagram: null, created_at: '' },
        { id: 2, stage: 'clarify', role: 'interviewer', text: 'Small, medium, large.', code: null, diagram: null, created_at: '' },
      ],
    })
    const send = vi.spyOn(api, 'lldSend').mockResolvedValue(answered)
    await w.find('textarea.text').setValue('Sizes?')
    await btn(w, 'Send')!.trigger('click')
    await flushPromises()
    expect(send).toHaveBeenCalledWith(5, { text: 'Sizes?' })
    expect(w.findAll('.msg')).toHaveLength(2)

    vi.spyOn(api, 'lldAdvance').mockResolvedValue({ ...answered, current_stage: 'classes', stage_index: 1 })
    await w.find('button.advance').trigger('click')
    await flushPromises()
    expect(w.find('li.current').text()).toContain('Core classes')

    await btn(w, 'Finish interview')!.trigger('click')
    expect(w.text()).toContain('How confident')
    const graded = sess({
      ...answered,
      status: 'solved',
      current_stage: 'done',
      stage_index: 5,
      result: { struggle: 20, rubric_pct: 0.5, grading: { scores: { solid: { score: 2, reason: 'Some strategy' } }, summary: 'OK', strengths: [], improvements: [] } },
      reference_design_md: 'Reference text',
    })
    const finish = vi.spyOn(api, 'lldFinish').mockResolvedValue({
      finish: { status: 'solved', struggle: 20, rubric_pct: 0.5, clean: true, interval_days: 14, next_review_at: '2026-12-18T05:00:00Z', mastered: false },
      session: graded,
    })
    await btn(w, 'Unsure')!.trigger('click')
    await flushPromises()
    expect(finish).toHaveBeenCalledWith(5, 'solved', 1)
    expect(w.text()).toContain('Interview graded')
    expect(w.text()).toContain('Rubric 50%')
    expect(w.text()).toContain('in 14 days')
    expect(w.find('textarea.text').exists()).toBe(false) // finished: no composer
    expect(btn(w, 'Give up')).toBeUndefined()

    // Practise again opens a fresh session
    const reopen = vi.spyOn(api, 'lldOpen').mockResolvedValue(sess({ id: 6 }))
    await btn(w, 'Practise again')!.trigger('click')
    await flushPromises()
    expect(reopen).toHaveBeenCalledWith('parking-lot')
    expect(w.find('textarea.text').exists()).toBe(true)
  })

  it('give up needs a second click, then offers the walkthrough tab', async () => {
    vi.spyOn(api, 'lldOpen').mockResolvedValue(sess())
    const finish = vi.spyOn(api, 'lldFinish').mockResolvedValue({
      finish: { status: 'gave_up', struggle: 100, rubric_pct: null, clean: false, interval_days: 1, next_review_at: '2026-12-05T05:00:00Z', mastered: false },
      session: sess({ status: 'gave_up', current_stage: 'done', stage_index: 5, result: { struggle: 100, rubric_pct: null, grading: null }, reference_design_md: 'Ref' }),
    })
    vi.spyOn(api, 'walkthrough').mockResolvedValue({ available: true, started: false, step: 0, total: 6, finished: false, step_done: false, steps: [], messages: [] })
    const w = mount(LldWorkspaceView, { props: { slug: 'parking-lot' }, global: { stubs } })
    await flushPromises()
    await btn(w, 'Give up')!.trigger('click')
    expect(finish).not.toHaveBeenCalled()
    await btn(w, 'Click again')!.trigger('click')
    await flushPromises()
    expect(finish).toHaveBeenCalledWith(5, 'gave_up', undefined)
    await btn(w, 'Learn it step by step')!.trigger('click')
    await flushPromises()
    expect(w.findAll('[role=tab]').map((t) => t.text())).toContain('Walkthrough')
    expect(api.walkthrough).toHaveBeenCalledWith(5, true)
  })

  it('Need Help opens the LLD help panel', async () => {
    vi.spyOn(api, 'lldOpen').mockResolvedValue(sess())
    const help = vi.spyOn(api, 'lldHelp').mockResolvedValue({ level: 0, max_level: 5, level_names: {}, solution_confirmed: false, messages: [] })
    const w = mount(LldWorkspaceView, { props: { slug: 'parking-lot' }, global: { stubs } })
    await flushPromises()
    await btn(w, 'Need Help')!.trigger('click')
    await flushPromises()
    expect(help).toHaveBeenCalledWith(5)
    expect(w.text()).toContain('The coach sees the recent interview conversation')
  })

  it('shows a load error with a way back', async () => {
    vi.spyOn(api, 'lldOpen').mockRejectedValue(new ApiError(404, "LLD question 'nope' not found"))
    const w = mount(LldWorkspaceView, { props: { slug: 'nope' }, global: { stubs } })
    await flushPromises()
    expect(w.find('.error-box').text()).toContain('not found')
  })
})
