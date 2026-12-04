import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import type { HistoryItem, RoadmapConcept } from '@/api/types'
import LineChart from '@/components/charts/LineChart.vue'
import { nearestIndex } from '@/components/charts/scale'
import { mountPage } from '@/test/mountPage'
import HistoryView from './HistoryView.vue'
import RoadmapView from './RoadmapView.vue'

function concept(slug: string, tier: string, status: RoadmapConcept['status'], solved = 0, total = 3): RoadmapConcept {
  return {
    slug, name: slug.replace(/-/g, ' '), tier, order: 0, description: `About ${slug}`, score: status === 'available' ? null : 70,
    attempts: status === 'available' || status === 'locked' ? 0 : 2, mastered: status === 'mastered', weak: status === 'weak',
    clean_day_streak: 1, status, problem_count: total, solved_count: solved, prereqs: tier === 'core' ? ['arrays'] : [],
  }
}

const ROADMAP = {
  track: 'algorithms' as const,
  tracks: [{ track: 'algorithms' as const, solved: 7, total: 10, concepts: 4 }],
  tiers: [
    { tier: 'foundation', solved: 5, total: 6, mastered: 1, concepts: [concept('arrays', 'foundation', 'mastered', 3, 3), concept('stacks', 'foundation', 'in_progress', 2, 3)] },
    { tier: 'core', solved: 0, total: 3, mastered: 0, concepts: [concept('sliding-window', 'core', 'weak', 0, 3)] },
    { tier: 'advanced', solved: 0, total: 2, mastered: 0, concepts: [concept('graphs', 'advanced', 'locked', 0, 2)] },
  ],
}

describe('nearestIndex', () => {
  it('snaps to the closest x', () => {
    expect(nearestIndex([], 5)).toBe(-1)
    expect(nearestIndex([0, 10, 20], 4)).toBe(0)
    expect(nearestIndex([0, 10, 20], 6)).toBe(1)
    expect(nearestIndex([0, 10, 20], 99)).toBe(2)
    expect(nearestIndex([0, 10, 20], -5)).toBe(0)
  })
})

describe('LineChart', () => {
  it('draws one path through all points on a fixed 0-100 scale, with an empty state', () => {
    const w = mount(LineChart, { props: { title: 'Struggle', points: [{ label: 'a', value: 0 }, { label: 'b', value: 100 }] } })
    const d = w.find('path.line').attributes('d')!
    expect(d.startsWith('M')).toBe(true)
    expect(d.split('L')).toHaveLength(2)
    expect(w.findAll('circle.dot')).toHaveLength(2)
    expect(w.find('svg').attributes('aria-label')).toContain('latest 100')
    const empty = mount(LineChart, { props: { title: 'X', points: [] } })
    expect(empty.text()).toContain('No data yet')
  })
  it('compact shows the latest value in the caption', () => {
    const w = mount(LineChart, { props: { title: 'Arrays', compact: true, points: [{ label: 'a', value: 40 }, { label: 'b', value: 65 }] } })
    expect(w.find('.last').text()).toBe('65')
  })
})

describe('RoadmapView', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('groups concepts by tier and selects the weakest concept by default', async () => {
    vi.spyOn(api, 'roadmap').mockResolvedValue(ROADMAP)
    const { w } = await mountPage(RoadmapView, '/roadmap')
    await flushPromises()
    expect(w.findAll('section.tier h2').map((h) => h.text())).toEqual(['FOUNDATION', 'CORE', 'ADVANCED'])
    expect(w.find('section.tier .count').text()).toBe('5/6')
    const on = w.find('.pill.on')
    expect(on.text()).toContain('sliding window') // weak beats in_progress
    expect(w.find('.detail h2').text()).toBe('SLIDING WINDOW')
    expect(w.find('.detail').text()).toContain('arrays') // prerequisite named
    // status is in the pill for screen readers even though only the icon shows
    expect(on.find('.sr-only').text()).toBe('Weak')
  })

  it('selecting a concept updates the card, the URL and the Practice link', async () => {
    vi.spyOn(api, 'roadmap').mockResolvedValue(ROADMAP)
    const { w, router } = await mountPage(RoadmapView, '/roadmap')
    await flushPromises()
    const stacks = w.findAll('.pill').find((p) => p.text().includes('stacks'))!
    await stacks.trigger('click')
    await flushPromises()
    expect(stacks.attributes('aria-pressed')).toBe('true')
    expect(w.find('.detail h2').text()).toBe('STACKS')
    expect(w.find('[role=progressbar]').attributes('aria-valuenow')).toBe('67')
    expect(router.currentRoute.value.query.c).toBe('stacks')
    expect(w.find('a.practice').attributes('href')).toBe('/problems?concept=stacks')
  })

  it('honours ?c= from the URL', async () => {
    vi.spyOn(api, 'roadmap').mockResolvedValue(ROADMAP)
    const { w } = await mountPage(RoadmapView, '/roadmap?c=graphs')
    await flushPromises()
    expect(w.find('.detail h2').text()).toBe('GRAPHS')
    expect(w.find('.detail').text()).toContain('Practise the prerequisites first')
  })
})

function item(over: Partial<HistoryItem>): HistoryItem {
  return {
    kind: 'problem', id: 1, slug: 'pair-to-target', title: 'Pair to Target', difficulty: 'easy', status: 'solved',
    started_at: '2026-12-01T10:00:00Z', ended_at: '2026-12-01T10:20:00Z', active_seconds: 1200, struggle: 5,
    max_help_level: 0, submits: 2, last_verdict: 'passed', rubric_pct: null, is_review: false, ...over,
  }
}

describe('HistoryView', () => {
  beforeEach(() => vi.restoreAllMocks())
  const trends = { struggle: [{ kind: 'problem' as const, id: 1, title: 'Pair', at: '2026-12-01T10:20:00Z', struggle: 5 }], concepts: [{ slug: 'arrays', name: 'Arrays', points: [{ at: '2026-12-01T10:20:00Z', score: 95 }] }] }

  it('lists attempts and expands a problem attempt with its code', async () => {
    vi.spyOn(api, 'history').mockResolvedValue({ total: 2, items: [item({}), item({ kind: 'lld', id: 7, title: 'Parking Garage', status: 'gave_up', struggle: 100, last_verdict: null, rubric_pct: null })] })
    vi.spyOn(api, 'historyTrends').mockResolvedValue(trends)
    const detail = vi.spyOn(api, 'historySession').mockResolvedValue({
      kind: 'problem', id: 1, problem: { slug: 'pair-to-target', title: 'Pair', difficulty: 'easy' }, status: 'solved',
      started_at: '', ended_at: null, active_seconds: 1200, struggle: 5, confidence: 0, max_help_level: 0, failed_submissions: 1,
      scheduled: { interval_days: 14, at: '' },
      submissions: [{ id: 3, mode: 'submit', verdict: 'passed', passed: 12, total: 12, runtime_ms: 4, language: 'python', code: 'class Solution: MARKER', failing_case: null, created_at: '2026-12-01T10:19:00Z', review: null }],
    })
    const { w } = await mountPage(HistoryView, '/history')
    await flushPromises()
    const rows = w.findAll('tr.row')
    expect(rows).toHaveLength(2)
    expect(rows[0].text()).toContain('Pair to Target')
    expect(rows[1].text()).toContain('LLD')
    expect(rows[1].text()).toContain('Gave up')
    expect(detail).not.toHaveBeenCalled() // details load only when expanded
    await rows[0].trigger('click')
    await flushPromises()
    expect(detail).toHaveBeenCalledWith(1)
    expect(w.find('.detail-row').text()).toContain('MARKER')
    expect(w.find('.detail-row').text()).toContain('14 days')
    expect(rows[0].attributes('aria-expanded')).toBe('true')
    // charts: struggle line + one concept small multiple
    expect(w.findAll('figure')).toHaveLength(2)
  })

  it('filters reset paging and are sent to the API', async () => {
    const hist = vi.spyOn(api, 'history').mockResolvedValue({ total: 60, items: [item({})] })
    vi.spyOn(api, 'historyTrends').mockResolvedValue({ struggle: [], concepts: [] })
    const { w } = await mountPage(HistoryView, '/history')
    await flushPromises()
    expect(w.text()).toContain('PAGE 1 OF 3')
    await w.findAll('.pager button')[1].trigger('click')
    await flushPromises()
    expect(hist).toHaveBeenLastCalledWith({ kind: undefined, status: undefined, limit: 25, offset: 25 })
    await w.findAll('select')[0].setValue('lld')
    await flushPromises()
    expect(hist).toHaveBeenLastCalledWith({ kind: 'lld', status: undefined, limit: 25, offset: 0 })
  })

  it('shows an empty state', async () => {
    vi.spyOn(api, 'history').mockResolvedValue({ total: 0, items: [] })
    vi.spyOn(api, 'historyTrends').mockResolvedValue({ struggle: [], concepts: [] })
    const { w } = await mountPage(HistoryView, '/history')
    await flushPromises()
    expect(w.text()).toContain('No attempts yet')
    expect(w.text()).toContain('Finish a few problems')
  })
})
