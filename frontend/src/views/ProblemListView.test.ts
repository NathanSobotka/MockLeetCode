import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import type { ProblemSummary } from '@/api/types'
import { mountPage } from '@/test/mountPage'
import fx from '../../visual/fixtures/problems.json'
import ProblemListView from './ProblemListView.vue'

const page = fx['/api/problems'] as unknown as { items: ProblemSummary[]; total: number; page: number; page_size: number }

function mocks(over: Partial<typeof page> = {}) {
  const problems = vi.spyOn(api, 'problems').mockResolvedValue({ ...page, ...over })
  vi.spyOn(api, 'progress').mockResolvedValue(fx['/api/progress'] as never)
  vi.spyOn(api, 'dashboard').mockResolvedValue(fx['/api/dashboard'] as never)
  return problems
}

describe('ProblemListView (Bento)', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('renders rows with the mockup colour rules', async () => {
    mocks()
    const { w } = await mountPage(ProblemListView, '/problems')
    await flushPromises()
    expect(w.text()).toContain('30 PROBLEMS · 14 SOLVED')
    expect(w.text()).toContain('9 SHOWN')
    const rows = w.findAll('a.prow')
    expect(rows).toHaveLength(9)
    expect(rows[0].text()).toContain('0001')
    expect(rows[0].text()).toContain('HASH MAPS')            // short concept label
    const st = (i: number) => rows[i].find('.pstatus')
    expect(st(0).text()).toBe('SOLVED')
    expect(st(4).text()).toBe('TRIED')
    expect((st(4).element as HTMLElement).style.color).toBe('rgb(200, 120, 78)')
    expect(st(8).text()).toBe('—')
    const hard = rows[8].findAll('span.m')[2]
    expect(hard.text()).toBe('HARD')
    expect((hard.element as HTMLElement).style.color).toBe('rgb(200, 120, 78)')
    expect(w.find('a.resume').attributes('href')).toBe('/problems/next-taller-building')
    expect(w.find('nav a[aria-current="page"]').text()).toBe('Problems')
    expect(w.find('.pager').exists()).toBe(false)
  })

  it('difficulty pills and concept rows write the filters to the URL', async () => {
    mocks()
    const { w, router } = await mountPage(ProblemListView, '/problems')
    await flushPromises()
    const pills = w.findAll('[aria-label="Filter by difficulty"] button')
    expect(pills.map((b) => b.attributes('aria-pressed'))).toEqual(['true', 'false', 'false', 'false'])
    await pills[3].trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ difficulty: ['hard'] })
    expect(w.findAll('[aria-label="Filter by difficulty"] button')[3].attributes('aria-pressed')).toBe('true')

    const stacks = w.findAll('button.crow').find((b) => b.text().startsWith('Stacks'))!
    await stacks.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.concept).toEqual(['stacks'])
    expect(w.findAll('button.crow').find((b) => b.text().startsWith('Stacks'))!.attributes('aria-pressed')).toBe('true')
  })

  it('opens the extra filter panel by itself when such a filter is active', async () => {
    mocks()
    const closed = await mountPage(ProblemListView, '/problems')
    await flushPromises()
    expect(closed.w.find('#more-filters').exists()).toBe(false)
    await closed.w.find('.link-btn[aria-controls=more-filters]').trigger('click')
    expect(closed.w.find('#more-filters').exists()).toBe(true)

    const open = await mountPage(ProblemListView, '/problems?status=attempted')
    await flushPromises()
    expect(open.w.find('#more-filters').exists()).toBe(true)
    const tried = open.w.findAll('[aria-label="Filter by status"] button').find((b) => b.text() === 'TRIED')!
    expect(tried.attributes('aria-pressed')).toBe('true')
  })

  it('shows paging only for long lists', async () => {
    const spy = mocks({ total: 120 })
    const { w, router } = await mountPage(ProblemListView, '/problems')
    await flushPromises()
    expect(w.find('.pager').text()).toContain('PAGE 1 / 3')
    await w.findAll('.pager button')[1].trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.page).toBe('2')
    expect(spy).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2, page_size: 50 }))
  })

  it('the TIMER toggle is off by default and remembered', async () => {
    localStorage.removeItem('mocklc:timed')
    const { w } = await mountPage(ProblemListView, '/problems')
    await flushPromises()
    const btn = w.findAll('button').find((b) => b.text().startsWith('⏱ TIMER'))!
    expect(btn.attributes('aria-pressed')).toBe('false')
    await btn.trigger('click')
    expect(btn.text()).toBe('⏱ TIMER ON')
    expect(btn.attributes('aria-pressed')).toBe('true')
    await flushPromises()
    expect(localStorage.getItem('mocklc:timed')).toBe('1')
    await btn.trigger('click')
  })
})
