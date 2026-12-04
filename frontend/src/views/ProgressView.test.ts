import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import type { HistoryPage, ProgressData } from '@/api/types'
import { mountPage } from '@/test/mountPage'
import fx from '../../visual/fixtures/progress.json'
import ProgressView from './ProgressView.vue'

const progress = fx['/api/progress'] as unknown as ProgressData
const history = fx['/api/history'] as unknown as HistoryPage

describe('ProgressView', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(api, 'progress').mockResolvedValue(progress)
    vi.spyOn(api, 'history').mockResolvedValue(history)
  })

  it('shows solved, acceptance, streak and difficulty meters', async () => {
    const { w } = await mountPage(ProgressView, '/progress')
    await flushPromises()
    expect(w.find('.solved .big').text()).toBe('14/30')
    expect(w.text()).toContain('47% OF THE SET')
    expect(w.text()).toContain('ACCEPTANCE · 41 SUBMISSIONS')
    expect(w.text()).toContain('STREAK 06 · BEST 09')
    const bars = w.findAll('.diff [role=progressbar]')
    expect(bars.map((b) => b.attributes('aria-valuenow'))).toEqual(['7', '6', '1'])
  })

  it('draws 84 heatmap cells ending today, with blank future days and counts in tooltips', async () => {
    const { w } = await mountPage(ProgressView, '/progress')
    await flushPromises()
    const cells = w.findAll('.cells span')
    expect(cells).toHaveLength(84)
    // 2026-12-03 is a Thursday: Fri/Sat/Sun of the last column are in the future.
    expect(cells.slice(-3).every((c) => c.attributes('title') === '')).toBe(true)
    expect(cells[80].attributes('title')).toMatch(/runs\/submits/)
    expect(w.find('.cells').attributes('aria-label')).toContain('Current streak 6 days')
  })

  it('lists 8 concepts linking to filtered problems and recent attempts linking to the problem and History', async () => {
    const { w } = await mountPage(ProgressView, '/progress')
    await flushPromises()
    const rows = w.findAll('.crow')
    expect(rows).toHaveLength(8)
    expect(rows[0].attributes('href')).toBe('/problems?concept=arrays')
    expect(rows[0].text()).toContain('(mastered)')
    const recent = w.findAll('.srow')
    expect(recent.map((r) => r.findAll('span').at(-1)!.text())).toEqual(['WA', 'AC', 'TLE', 'AC', 'AC'])
    expect(recent[0].attributes('href')).toBe('/problems/next-taller-building')
    expect(w.find('a[href="/history"]').exists()).toBe(true)
  })

  it('switches the weekly charts to a table', async () => {
    const { w } = await mountPage(ProgressView, '/progress')
    await flushPromises()
    const toggle = w.find('.weekly button')
    await toggle.trigger('click')
    expect(toggle.attributes('aria-pressed')).toBe('true')
    expect(w.findAll('.wtable tbody tr')).toHaveLength(12)
  })
})
