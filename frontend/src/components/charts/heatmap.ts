import type { HeatDay } from '@/api/types'

/** 0 = no activity, 1-4 = ramp steps. Fixed thresholds so a day's shade means
 * the same thing every week (not relative to the busiest day). */
export function heatLevel(submissions: number): number {
  if (submissions <= 0) return 0
  if (submissions <= 2) return 1
  if (submissions <= 5) return 2
  if (submissions <= 10) return 3
  return 4
}

export interface HeatCell {
  day: HeatDay
  col: number
  row: number // 0 = Sunday ... 6 = Saturday
}

/** GitHub-style layout: one column per week (Sunday-first), one row per weekday. */
export function layoutWeeks(days: HeatDay[]) {
  const cells: HeatCell[] = []
  const months: { col: number; label: string }[] = []
  if (!days.length) return { cells, months, columns: 0 }
  const first = new Date(days[0].date + 'T00:00:00')
  const offset = first.getDay()
  let lastMonth = -1
  days.forEach((day, i) => {
    const idx = i + offset
    const col = Math.floor(idx / 7)
    const row = idx % 7
    cells.push({ day, col, row })
    const d = new Date(day.date + 'T00:00:00')
    if (d.getMonth() !== lastMonth && row === 0) {
      // Label a month on the first week column that starts inside it.
      if (!months.length || col - months[months.length - 1].col >= 3) {
        months.push({ col, label: d.toLocaleDateString(undefined, { month: 'short' }) })
      }
      lastMonth = d.getMonth()
    }
  })
  return { cells, months, columns: Math.floor((days.length - 1 + offset) / 7) + 1 }
}
