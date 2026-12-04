import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { api } from '@/api/client'
import type { ConceptLesson, ProblemDetail, Quality } from '@/api/types'
import { mountPage } from '@/test/mountPage'
import LearnView from '@/views/LearnView.vue'
import RubricView from '../RubricView.vue'
import ModeBanner from './ModeBanner.vue'
import QualityCard from './QualityCard.vue'

const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:any(.*)*', component: { template: '<div />' } }] })
const problem = (over: Partial<ProblemDetail>) => ({
  mode: 'solve', refactor_goals: [], pattern: null,
  concepts: [{ slug: 'debug-off-by-one', name: 'Off-by-One and Boundaries', primary: true }], ...over,
}) as ProblemDetail

describe('ModeBanner', () => {
  it('is empty for ordinary problems', () => {
    expect(mount(ModeBanner, { props: { problem: problem({}) }, global: { plugins: [router] } }).find('.mode-banner').exists()).toBe(false)
  })
  it('explains debug mode and links the lesson', () => {
    const w = mount(ModeBanner, { props: { problem: problem({ mode: 'debug' }) }, global: { plugins: [router] } })
    expect(w.text()).toContain('This program has a bug')
    expect(w.get('a').attributes('href')).toBe('/learn/debug-off-by-one')
  })
  it('lists refactor goals and names the pattern', () => {
    const r = mount(ModeBanner, { props: { problem: problem({ mode: 'refactor', refactor_goals: ['one rule per place'] }) }, global: { plugins: [router] } })
    expect(r.findAll('.goals li').map((x) => x.text())).toEqual(['one rule per place'])
    const p = mount(ModeBanner, { props: { problem: problem({ mode: 'pattern', pattern: 'abstract-factory' }) }, global: { plugins: [router] } })
    expect(p.text()).toContain('DESIGN PATTERN · ABSTRACT FACTORY')
  })
  it('explains database (SQL) problems and links the SQL lesson', () => {
    const w = mount(ModeBanner, { props: { problem: problem({ mode: 'sql', concepts: [{ slug: 'sql-joins', name: 'Joins', primary: true }] }) }, global: { plugins: [router] } })
    expect(w.text()).toContain('DATABASE · SQL')
    expect(w.text()).toContain('Write one SQL query')
    expect(w.get('a').attributes('href')).toBe('/learn/sql-joins')
  })
})

describe('QualityCard', () => {
  it('debug: lines changed versus the intended fix', () => {
    const q: Quality = { type: 'debug', lines_changed: 3, ideal_lines: 1, fix_score: 80, score: 80, note: 'larger change than needed' }
    const w = mount(QualityCard, { props: { quality: q } })
    expect(w.get('.big').text()).toBe('80/100')
    expect(w.text()).toContain('3 lines changed · the intended fix needs about 1')
    expect(w.text()).toContain('AI REVIEW BELOW ADDS TO IT')
  })
  it('refactor: before/after table marks improvements', () => {
    const m = { lines: 10, functions: 1, longest_function: 20, max_nesting: 4, branches: 8, duplicate_lines: 3, short_names: 2 }
    const q: Quality = { type: 'refactor', before: m, after: { ...m, max_nesting: 1, short_names: 3 }, metric_score: 60, score: 72, goals: [], rubric_pct: 0.8 }
    const w = mount(QualityCard, { props: { quality: q } })
    const rows = w.findAll('tbody tr')
    expect(rows[1].findAll('td')[2].classes()).toContain('better')
    expect(rows[4].findAll('td')[2].classes()).toContain('worse')
    expect(w.text()).toContain('MEASURED + AI REVIEW')
  })
  it('pattern: structure issues; no score until the tests pass', () => {
    const q: Quality = { type: 'pattern', pattern: 'observer', structure_issues: ['Subject knows a concrete observer'], structure_ok: false, structure_score: null, score: null }
    const w = mount(QualityCard, { props: { quality: q } })
    expect(w.get('.big').text()).toBe('—')
    expect(w.text()).toContain('Subject knows a concrete observer')
  })
})

describe('RubricView', () => {
  it('draws 0-4 pips per category', () => {
    const w = mount(RubricView, { props: { review: { kind: 'rubric', mode: 'debug', categories: { root_cause: 'x', robustness: 'y' },
      scores: { root_cause: { score: 3, reason: 'r' }, robustness: { score: 1, reason: 's' } }, summary: 'ok', strengths: [], improvements: [] } } })
    expect(w.findAll('.pips').map((p) => p.findAll('.on').length)).toEqual([3, 1])
    expect(w.find('.cat').text()).toBe('Root cause')
  })
})

describe('LearnView', () => {
  beforeEach(() => vi.restoreAllMocks())
  it('shows the lesson and its practice problems', async () => {
    const lesson: ConceptLesson = { slug: 'debug-off-by-one', name: 'Off-by-One and Boundaries', track: 'debugging', tier: 'foundation',
      description: 'Loop bounds.', lesson_md: '# Off-by-one\n\nKnow your **range**.',
      problems: [{ slug: 'shift-total', number: 1001, title: 'Debug: Shift Total', difficulty: 'easy', mode: 'debug', status: 'solved' }] }
    vi.spyOn(api, 'concept').mockResolvedValue(lesson)
    const { w } = await mountPage(LearnView, '/learn/debug-off-by-one')
    await flushPromises()
    expect(w.find('h1').text()).toBe('OFF-BY-ONE AND BOUNDARIES')
    expect(w.find('.lesson strong').text()).toBe('range')
    expect(w.get('.prow').attributes('href')).toBe('/problems/shift-total')
    expect(w.get('.prow').text()).toContain('SOLVED')
  })
})
