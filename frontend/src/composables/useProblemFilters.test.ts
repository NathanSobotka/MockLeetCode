import { describe, expect, it } from 'vitest'
import { filtersToQuery, parseFilters } from './useProblemFilters'

describe('problem filters <-> URL', () => {
  it('parses single and repeated params', () => {
    const f = parseFilters({ difficulty: 'easy', concept: ['graphs', 'trees'], starred: 'true', page: '3' })
    expect(f.difficulty).toEqual(['easy'])
    expect(f.concept).toEqual(['graphs', 'trees'])
    expect(f.starred).toBe(true)
    expect(f.page).toBe(3)
  })

  it('defaults bad pages to 1', () => {
    expect(parseFilters({ page: 'abc' }).page).toBe(1)
    expect(parseFilters({ page: '-2' }).page).toBe(1)
  })

  it('drops empty values when building the URL', () => {
    expect(filtersToQuery({ difficulty: [], q: '', page: 1, starred: undefined })).toEqual({})
    expect(filtersToQuery({ status: ['solved'], source: 'classic', page: 2 })).toEqual({
      status: ['solved'],
      source: 'classic',
      page: '2',
    })
  })

  it('round-trips', () => {
    const f = { difficulty: ['hard'], concept: ['dynamic-programming'], status: ['due'], q: 'edit', page: 2 }
    expect(parseFilters(filtersToQuery(f))).toMatchObject(f)
  })
})
