import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { LldSessionState } from '@/api/types'
import { DIAGRAM_TEMPLATE, splitMermaid } from '@/lib/mermaidBlocks'
import LldComposer from './LldComposer.vue'
import LldResult from './LldResult.vue'
import LldTranscript from './LldTranscript.vue'
import StageStepper from './StageStepper.vue'

// Mermaid needs a real browser layout engine; draw a marker instead.
vi.mock('mermaid', () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn(async (_id: string, src: string) => {
      if (src.includes('BROKEN')) throw new Error('Parse error on line 2')
      return { svg: `<svg data-test="mmd">${src.length}</svg>` }
    }),
  },
}))

const stubs = { VueMonacoEditor: { props: ['value'], template: '<textarea class="monaco-stub" />' } }

describe('splitMermaid', () => {
  it('splits prose and diagrams, keeping order', () => {
    const parts = splitMermaid('Intro\n\n```mermaid\nclassDiagram\n  class A\n```\n\nAfter')
    expect(parts.map((p) => p.kind)).toEqual(['md', 'mermaid', 'md'])
    expect(parts[1].text).toBe('classDiagram\n  class A')
  })
  it('leaves other code fences and unclosed fences as prose', () => {
    expect(splitMermaid('```python\nx=1\n```')).toEqual([{ kind: 'md', text: '```python\nx=1\n```' }])
    expect(splitMermaid('```mermaid\nclassDiagram')[0].kind).toBe('md')
  })
  it('handles Windows line endings', () => {
    expect(splitMermaid('```mermaid\r\nclassDiagram\r\n```')[0]).toEqual({ kind: 'mermaid', text: 'classDiagram' })
  })
})

describe('StageStepper', () => {
  const stages = [
    { key: 'clarify', goal: 'Ask questions' },
    { key: 'classes', goal: 'Find classes' },
    { key: 'new_requirement', goal: 'Extend' },
  ]
  it('marks done/current stages, shows only the current goal, and advances', async () => {
    const w = mount(StageStepper, { props: { stages, currentIndex: 1, canAdvance: true } })
    expect(w.findAll('li.done')).toHaveLength(1)
    expect(w.find('li.current').text()).toContain('Find classes')
    expect(w.text()).not.toContain('Ask questions')
    expect(w.find('li.current').attributes('aria-current')).toBe('step')
    await w.find('button.advance').trigger('click')
    expect(w.emitted('advance')).toHaveLength(1)
    expect(w.find('button.advance').text()).toContain('New requirement')
  })
  it('disables advancing on the last stage and hides it when finished', () => {
    const last = mount(StageStepper, { props: { stages, currentIndex: 2, canAdvance: true } })
    expect(last.find('button.advance').attributes('disabled')).toBeDefined()
    const done = mount(StageStepper, { props: { stages, currentIndex: 5, canAdvance: false } })
    expect(done.find('button.advance').exists()).toBe(false)
    expect(done.findAll('li.done')).toHaveLength(3)
  })
})

describe('LldComposer', () => {
  beforeEach(() => localStorage.clear())

  it('sends text only when code and diagram are unchanged', async () => {
    const send = vi.fn().mockResolvedValue(true)
    const w = mount(LldComposer, { props: { sessionId: 1, busy: false, send }, global: { stubs } })
    expect(w.find('button.btn-primary').attributes('disabled')).toBeDefined()
    await w.find('textarea.text').setValue('Which vehicles fit which spots?')
    await w.find('button.btn-primary').trigger('click')
    await flushPromises()
    expect(send).toHaveBeenCalledWith({ text: 'Which vehicles fit which spots?' })
    expect((w.find('textarea.text').element as HTMLTextAreaElement).value).toBe('')
  })

  it('attaches the diagram once after it changes, then not again', async () => {
    const send = vi.fn().mockResolvedValue(true)
    const w = mount(LldComposer, { props: { sessionId: 2, busy: false, send }, global: { stubs } })
    await w.findAll('[role=tab]')[2].trigger('click')
    const src = 'classDiagram\n  class Garage'
    await w.find('textarea.mmd').setValue(src)
    expect(w.text()).toContain('Will attach: diagram')
    await w.find('button.btn-primary').trigger('click') // diagram alone is a valid message
    await flushPromises()
    expect(send).toHaveBeenLastCalledWith({ text: '', diagram: src })
    await w.find('textarea.text').setValue('next point')
    await w.find('button.btn-primary').trigger('click')
    await flushPromises()
    expect(send).toHaveBeenLastCalledWith({ text: 'next point' })
  })

  it('keeps the draft when sending fails, and restores drafts per session', async () => {
    const send = vi.fn().mockResolvedValue(false)
    const w = mount(LldComposer, { props: { sessionId: 3, busy: false, send }, global: { stubs } })
    await w.find('textarea.text').setValue('my draft')
    await w.find('button.btn-primary').trigger('click')
    await flushPromises()
    expect((w.find('textarea.text').element as HTMLTextAreaElement).value).toBe('my draft')
    w.unmount()
    const again = mount(LldComposer, { props: { sessionId: 3, busy: false, send }, global: { stubs } })
    expect((again.find('textarea.text').element as HTMLTextAreaElement).value).toBe('my draft')
    const other = mount(LldComposer, { props: { sessionId: 4, busy: false, send }, global: { stubs } })
    expect((other.find('textarea.text').element as HTMLTextAreaElement).value).toBe('')
  })

  it('does not attach the untouched template', async () => {
    const send = vi.fn().mockResolvedValue(true)
    const w = mount(LldComposer, { props: { sessionId: 5, busy: false, send }, global: { stubs } })
    await w.findAll('[role=tab]')[2].trigger('click')
    expect((w.find('textarea.mmd').element as HTMLTextAreaElement).value).toBe(DIAGRAM_TEMPLATE)
    expect(w.text()).not.toContain('Will attach')
  })
})

describe('LldTranscript', () => {
  it('labels speakers, adds stage dividers and draws attached diagrams', async () => {
    const w = mount(LldTranscript, {
      props: {
        messages: [
          { id: 1, stage: 'clarify', role: 'user', text: 'Q?', code: null, diagram: null, created_at: '' },
          { id: 2, stage: 'clarify', role: 'interviewer', text: 'Good **question**.', code: null, diagram: null, created_at: '' },
          { id: 3, stage: 'classes', role: 'user', text: '', code: 'class A: pass', diagram: 'classDiagram\n class A', created_at: '' },
        ],
      },
    })
    await new Promise((r) => setTimeout(r, 5))
    await flushPromises()
    expect(w.findAll('.divider').map((d) => d.text())).toEqual(['Clarify requirements', 'Core classes'])
    expect(w.find('.msg.interviewer').html()).toContain('<strong>question</strong>')
    expect(w.find('[data-test=mmd]').exists()).toBe(true)
    expect(w.find('details').text()).toContain('1 lines')
  })
})

function finishedSession(over: Partial<LldSessionState> = {}): LldSessionState {
  return {
    id: 9,
    status: 'solved',
    current_stage: 'done',
    stage_index: 5,
    active_seconds: 1800,
    max_help_level: 0,
    question: { slug: 'parking-lot', title: 'Parking Garage', difficulty: 'easy', target_minutes: 45, prompt_md: 'p', stages: [], rubric_categories: [] },
    new_requirement_md: 'EV spots',
    messages: [],
    result: {
      struggle: 12,
      rubric_pct: 0.75,
      grading: {
        scores: {
          requirements: { score: 4, reason: 'Asked about sizes' },
          edge_cases: { score: 1, reason: 'Missed full garage' },
        },
        summary: 'Good structure.',
        strengths: ['Clear classes'],
        improvements: ['Handle a full garage'],
      },
    },
    reference_design_md: 'Ref\n\n```mermaid\nclassDiagram\n  class Garage\n```',
    ...over,
  }
}

describe('LldResult', () => {
  it('shows the rubric with reasons and the reference design', () => {
    const w = mount(LldResult, { props: { session: finishedSession(), finish: null } })
    expect(w.text()).toContain('Rubric 75%')
    const meters = w.findAll('[role=meter]')
    expect(meters.map((m) => m.attributes('aria-valuenow'))).toEqual(['4', '1'])
    expect(meters[1].findAll('.seg.on')).toHaveLength(1)
    expect(w.text()).toContain('Missed full garage')
    expect(w.text()).toContain('Handle a full garage')
    expect(w.find('details.reference').exists()).toBe(true)
    expect(w.text()).not.toContain('Learn it step by step')
  })
  it('offers the walkthrough after giving up', async () => {
    const w = mount(LldResult, { props: { session: finishedSession({ status: 'gave_up', result: { struggle: 100, rubric_pct: null, grading: null } }), finish: null } })
    expect(w.findAll('[role=meter]')).toHaveLength(0)
    const btn = w.findAll('button').find((b) => b.text().includes('Learn it step by step'))!
    await btn.trigger('click')
    expect(w.emitted('walkthrough')).toHaveLength(1)
  })
})
