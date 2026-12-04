import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import type { Dashboard } from '@/api/types'
import { mountPage } from '@/test/mountPage'
import DashboardView from './DashboardView.vue'

function dashboard(over: Partial<Dashboard> = {}): Dashboard {
  return {
    today: '2026-12-03', timezone: 'UTC',
    resume: { id: 15, number: 15, slug: 'next-taller-building', title: 'Next Taller Building', difficulty: 'medium', concept: { slug: 'stacks', name: 'Stacks' } },
    up_next: [
      { id: 15, number: 15, slug: 'next-taller-building', title: 'Next Taller Building', difficulty: 'medium', concept: null },
      { id: 30, number: 30, slug: 'largest-skyline-rectangle', title: 'Largest Skyline Rectangle', difficulty: 'hard', concept: null },
    ],
    acceptance: { submits: 41, accepted: 28, pct: 68 },
    sessions_total: 26,
    week_minutes: [35, 50, 20, 65, 80, 40, 55].map((minutes, i) => ({ date: `2026-11-${27 + i}`, minutes })),
    due_reviews: [
      { review_item_id: 1, item_type: 'problem', slug: 'balanced-brackets', title: 'Balanced Brackets', difficulty: 'easy', reason: 'scheduled', last_struggle: 40, interval_days: 3, due_day: '2026-12-01', days_overdue: 2 },
      { review_item_id: 2, item_type: 'lld', slug: 'parking-lot', title: 'Parking Lot', difficulty: 'medium', reason: 'scheduled', last_struggle: 20, interval_days: 7, due_day: '2026-12-03', days_overdue: 0 },
    ],
    recommended: null, weak_concepts: [], concepts_started: 2, concepts_mastered: 0, concepts_total: 16,
    goal: { daily: 2, solved_today: 0, minutes_today: 55 },
    streak: { current: 6, longest: 9 },
    progress: { solved: 14, total: 30, attempted: 3, mastered: 0, by_difficulty: { easy: { solved: 7, total: 12 }, medium: { solved: 6, total: 12 }, hard: { solved: 1, total: 6 } } },
    ...over,
  }
}

describe('DashboardView (Bento)', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('renders the mockup cards from real dashboard data', async () => {
    vi.spyOn(api, 'dashboard').mockResolvedValue(dashboard())
    const { w } = await mountPage(DashboardView, '/')
    await flushPromises()
    const text = w.text()
    expect(text).toContain('THU 03.12 · SESSION 27')
    expect(w.find('h1').text()).toMatch(/^(TODAY|TONIGHT):STACKS\.$/)
    expect(text).toContain('Two reviews to warm up, then finish Next Taller Building.')
    expect(w.find('a.btn-primary').attributes('href')).toBe('/problems/next-taller-building')
    expect(text).toContain('14/30')
    expect(text).toContain('7 EASY · 6 MED · 1 HARD')
    expect(w.find('svg[role="img"]').attributes('aria-label')).toBe('68 percent acceptance')
    expect(w.find('circle[stroke="#F1E6CF"]').attributes('stroke-dasharray')).toBe('265 390')
    expect(text).toContain('06 DAYS')
    expect(text).toContain('BEST 09')
    expect(text).toContain('MINUTES · 5.8H')
    expect(text).toContain('0015')
    expect(text).toContain('0030')
  })

  it('ports the mockup rules: bar heights, busiest-day highlight, OVERDUE colour, nav state', async () => {
    vi.spyOn(api, 'dashboard').mockResolvedValue(dashboard())
    const { w } = await mountPage(DashboardView, '/')
    await flushPromises()
    const bars = w.findAll('.bar')
    expect(bars.map((b) => (b.element as HTMLElement).style.height)).toEqual(['48px', '69px', '28px', '89px', '110px', '55px', '76px'])
    expect((bars[4].element as HTMLElement).style.background).toBe('rgb(241, 230, 207)')
    expect((bars[0].element as HTMLElement).style.background).toBe('rgba(241, 230, 207, 0.32)')
    const rows = w.findAll('.review-row')
    expect(rows[0].text()).toContain('OVERDUE')
    expect((rows[0].findAll('span.m').at(-1)!.element as HTMLElement).style.color).toBe('rgb(200, 120, 78)')
    expect(rows[1].attributes('href')).toBe('/lld/parking-lot')
    expect(rows[1].text()).toContain('TODAY')
    const active = w.find('nav a[aria-current="page"]')
    expect(active.text()).toBe('Home')
    expect(w.find('.bento-glow').attributes('aria-hidden')).toBe('true')
  })

  it('handles a brand-new user: no submissions, no reviews, nothing to resume', async () => {
    vi.spyOn(api, 'dashboard').mockResolvedValue(dashboard({
      resume: null, up_next: [], due_reviews: [], acceptance: { submits: 0, accepted: 0, pct: null },
      week_minutes: Array.from({ length: 7 }, (_, i) => ({ date: `2026-11-${27 + i}`, minutes: 0 })),
      recommended: { slug: 'pair-to-target', title: 'Pair to Target', difficulty: 'easy', concept: { slug: 'two-pointers', name: 'Two Pointers' }, reason: 'start here' },
      streak: { current: 0, longest: 0 },
    }))
    const { w } = await mountPage(DashboardView, '/')
    await flushPromises()
    expect(w.find('h1').text()).toContain('TWO POINTERS.')
    expect(w.text()).toContain('Start Pair to Target.')
    expect(w.find('svg[role="img"]').attributes('aria-label')).toBe('No submissions yet')
    expect(w.findAll('circle')).toHaveLength(1)
    expect(w.text()).toContain('Nothing due today.')
    expect(w.text()).not.toContain('Start review')
    expect(w.findAll('.bar').every((b) => (b.element as HTMLElement).style.height === '8px')).toBe(true)
  })

  it('shows an error card when the API fails', async () => {
    vi.spyOn(api, 'dashboard').mockRejectedValue(new Error('backend down'))
    const { w } = await mountPage(DashboardView, '/')
    await flushPromises()
    expect(w.text()).toContain('COULD NOT LOAD THE DASHBOARD')
    expect(w.text()).toContain('backend down')
  })
})
