import { describe, expect, it } from 'vitest'
import { formatCustomInput, parseCustomInput } from './customInput'

const P = ['amounts', 'target']

describe('parseCustomInput', () => {
  it('parses several cases', () => {
    const r = parseCustomInput('amounts = [1, 2]\ntarget = 3\n\namounts = []\ntarget = 0', P)
    expect(r).toEqual({ ok: true, cases: [{ amounts: [1, 2], target: 3 }, { amounts: [], target: 0 }] })
  })

  it('handles Windows line endings and comments', () => {
    const r = parseCustomInput('# my case\r\namounts = [5]\r\ntarget = 5\r\n', P)
    expect(r.ok && r.cases).toEqual([{ amounts: [5], target: 5 }])
  })

  it('reports missing params', () => {
    const r = parseCustomInput('amounts = [1]', P)
    expect(r.ok).toBe(false)
    if (!r.ok) expect(r.error).toContain('missing target')
  })

  it('reports unknown params and bad JSON', () => {
    const bad = parseCustomInput('amounts = [1]\ntarget = 1\nfoo = 2', P)
    expect(!bad.ok && bad.error).toContain('unknown parameter "foo"')
    const json = parseCustomInput("amounts = [1,\ntarget = 1", P)
    expect(!json.ok && json.error).toContain('not valid JSON')
  })

  it('round-trips with formatCustomInput', () => {
    const cases = [{ amounts: [1, 2], target: 3 }, { amounts: [-1], target: -1 }]
    const r = parseCustomInput(formatCustomInput(cases), P)
    expect(r).toEqual({ ok: true, cases })
  })

  it('empty text means no cases', () => {
    expect(parseCustomInput('  \n\n', P)).toEqual({ ok: true, cases: [] })
  })
})
