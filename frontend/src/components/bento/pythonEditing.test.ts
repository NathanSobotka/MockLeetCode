// The Python indentation rules as plain regexes, without a browser. The e2e test
// (e2e/editor.e2e.ts) proves Monaco applies them while typing; this one pins exactly which lines
// match, which is quicker to read and to extend when a new keyword matters.
import { describe, expect, it } from 'vitest'
import type * as Monaco from 'monaco-editor'
import { pasteIndentEdits, pythonLanguageConfiguration } from './pythonEditing'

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

// REQ-EDIT-08: what the editor holds right after a paste -> what it holds once re-indented.
// `first`/`last` are the pasted lines (0-based), as Monaco reports them.
function afterPaste(text: string, first: number, last: number) {
  const lines = text.split('\n')
  for (const { line, indent } of pasteIndentEdits(lines, first, last, cfg)) {
    lines[line] = ' '.repeat(indent) + lines[line].trimStart()
  }
  return lines.join('\n')
}

describe('pasted blocks keep their nesting at the cursor level', () => {
  it('an unindented block pasted into a def body (Monaco alone leaves lines 2+ at column 0)', () => {
    expect(afterPaste('def s(xs):\n    total = 0\nfor x in xs:\n    total += x\nreturn total', 1, 4))
      .toBe('def s(xs):\n    total = 0\n    for x in xs:\n        total += x\n    return total')
  })
  it('a block that is already right is left alone (no double shift after Monaco)', () => {
    const ok = 'def s(xs):\n    total = 0\n    for x in xs:\n        total += x'
    expect(pasteIndentEdits(ok.split('\n'), 1, 3, cfg)).toEqual([])
  })
  it('copied from mid-line: the rest keeps its depth under a block opener', () => {
    expect(afterPaste('def s(xs):\n    for x in xs:\n                    y = x\n                    z = y', 1, 3))
      .toBe('def s(xs):\n    for x in xs:\n        y = x\n        z = y')
  })
  it('after return the next line goes one level up; else: snaps under its if', () => {
    expect(afterPaste('def s(x):\n    if x:\n        return 1\nelse:\n    return 2', 2, 4))
      .toBe('def s(x):\n    if x:\n        return 1\n    else:\n        return 2')
  })
  it('blank lines inside the block stay blank; single-line pastes are untouched', () => {
    expect(afterPaste('def s():\n    a = 1\n\nb = 2', 1, 3)).toBe('def s():\n    a = 1\n\n    b = 2')
    expect(pasteIndentEdits(['    a = 1'], 0, 0, cfg)).toEqual([])
  })
})
