// The Python indentation rules as plain regexes, without a browser. The e2e test
// (e2e/editor.e2e.ts) proves Monaco applies them while typing; this one pins exactly which lines
// match, which is quicker to read and to extend when a new keyword matters.
import { describe, expect, it } from 'vitest'
import type * as Monaco from 'monaco-editor'
import { pythonLanguageConfiguration } from './pythonEditing'

// Only IndentAction is read from the monaco namespace.
const fakeMonaco = { languages: { IndentAction: { None: 0, Indent: 1, IndentOutdent: 2, Outdent: 3 } } } as unknown as typeof Monaco
const cfg = pythonLanguageConfiguration(fakeMonaco)
const [indentRule, outdentRule] = cfg.onEnterRules!
const { increaseIndentPattern, decreaseIndentPattern } = cfg.indentationRules!

describe('Enter after a block opener indents', () => {
  it.each([
    'def f(self, x):', 'class Solution:', 'if a and b:', 'elif x > 1:', 'else:', 'for i in range(n):',
    'while left < right:', 'try:', 'except ValueError as e:', 'finally:', 'with open(p) as f:',
    'for x in y:  # loop', 'if x:   ',
  ])('%s', (line) => {
    expect(indentRule.beforeText.test(line)).toBe(true)
    expect(increaseIndentPattern.test(line)).toBe(true)
  })
  it.each(['x = {"a": 1}', 'return x', 's = "a:"  # no', 'print(d[1:2])'])('not after %s', (line) => {
    expect(indentRule.beforeText.test(line)).toBe(false)
  })
})

describe('Enter after a block-ending statement outdents', () => {
  it.each(['return', 'return [i, j]', '    pass', 'raise ValueError()', 'break', 'continue'])('%s', (line) => {
    expect(outdentRule.beforeText.test(line)).toBe(true)
  })
  it.each(['returned = 1', 'passes += 1', 'breakpoint()', 'x = 1'])('not after %s', (line) => {
    expect(outdentRule.beforeText.test(line)).toBe(false)
  })
})

describe('else / elif / except / finally snap back while typing', () => {
  it.each(['else:', '        else:', 'elif x == 2:', 'except KeyError:', 'except:', 'finally:', 'else:  # done'])('%s', (line) => {
    expect(decreaseIndentPattern.test(line)).toBe(true)
  })
  // Half-typed words and ordinary statements must not jump left.
  it.each(['else', 'elsewhere = 1', 'else_count += 1', 'finally_done = True', 'x = 1'])('not %s', (line) => {
    expect(decreaseIndentPattern.test(line)).toBe(false)
  })
})
