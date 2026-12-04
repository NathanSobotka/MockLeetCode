/**
 * Custom test input format, one case per block, blocks separated by a blank line:
 *
 *   amounts = [1, 3, 4]
 *   target = 7
 *
 *   amounts = []
 *   target = 0
 *
 * Each value is JSON. Returns parsed cases or a readable error.
 */
export type ParseResult = { ok: true; cases: Record<string, unknown>[] } | { ok: false; error: string }

export function parseCustomInput(text: string, paramNames: string[]): ParseResult {
  const blocks = text
    .replace(/\r\n/g, '\n')
    .split(/\n\s*\n/)
    .map((b) => b.trim())
    .filter(Boolean)
  const cases: Record<string, unknown>[] = []
  const expected = new Set(paramNames)

  for (const [bi, block] of blocks.entries()) {
    const c: Record<string, unknown> = {}
    for (const raw of block.split('\n')) {
      const line = raw.trim()
      if (!line || line.startsWith('#')) continue
      const eq = line.indexOf('=')
      if (eq <= 0) return { ok: false, error: `Case ${bi + 1}: expected "name = value", got "${line}"` }
      const name = line.slice(0, eq).trim()
      const valueText = line.slice(eq + 1).trim()
      if (!expected.has(name)) {
        return { ok: false, error: `Case ${bi + 1}: unknown parameter "${name}" (expected ${paramNames.join(', ')})` }
      }
      if (name in c) return { ok: false, error: `Case ${bi + 1}: "${name}" is given twice` }
      try {
        c[name] = JSON.parse(valueText)
      } catch {
        return { ok: false, error: `Case ${bi + 1}: "${name}" is not valid JSON: ${valueText}` }
      }
    }
    const missing = paramNames.filter((n) => !(n in c))
    if (missing.length) return { ok: false, error: `Case ${bi + 1}: missing ${missing.join(', ')}` }
    cases.push(c)
  }
  if (cases.length > 10) return { ok: false, error: 'At most 10 custom cases' }
  return { ok: true, cases }
}

export function formatCustomInput(cases: Record<string, unknown>[]): string {
  return cases.map((c) => Object.entries(c).map(([k, v]) => `${k} = ${JSON.stringify(v)}`).join('\n')).join('\n\n')
}
