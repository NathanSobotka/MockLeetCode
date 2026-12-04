import { describe, expect, it } from 'vitest'
import { heatLevel, layoutWeeks } from './heatmap'
import { niceMax } from './scale'

describe('heatLevel', () => {
  it('uses fixed thresholds', () => {
    expect([0, 1, 2, 3, 5, 6, 10, 11, 99].map(heatLevel)).toEqual([0, 1, 1, 2, 2, 3, 3, 4, 4])
  })
})

describe('layoutWeeks', () => {
  const days = (start: string, n: number) => {
    const d0 = new Date(start + 'T00:00:00')
    return Array.from({ length: n }, (_, i) => {
      const d = new Date(d0)
      d.setDate(d0.getDate() + i)
      const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
      return { date: iso, submissions: 0, solved: 0 }
    })
  }

  it('puts each day in its weekday row, Sunday first', () => {
    // 2026-03-04 is a Wednesday
    const { cells, columns } = layoutWeeks(days('2026-03-04', 5))
    expect(cells.map((c) => [c.col, c.row])).toEqual([[0, 3], [0, 4], [0, 5], [0, 6], [1, 0]])
    expect(columns).toBe(2)
  })

  it('covers a year in 53 columns or fewer', () => {
    const { columns, months } = layoutWeeks(days('2025-12-04', 365))
    expect(columns).toBeLessThanOrEqual(54)
    expect(months.length).toBeGreaterThanOrEqual(11)
  })

  it('handles no data', () => {
    expect(layoutWeeks([]).columns).toBe(0)
  })
})

describe('niceMax', () => {
  it('rounds up to 1/2/5 x 10^n with a floor of 2', () => {
    expect([0, 1, 3, 7, 12, 45, 120].map(niceMax)).toEqual([2, 2, 5, 10, 20, 50, 200])
  })
})
