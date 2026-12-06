// Python editing rules for the Monaco editor: VS Code-style auto-indentation.
//
// Why this exists: Monaco 0.58 ships a Python language configuration, but it is attached lazily
// (when the editor first "encounters" the language), and in this app that never happened, so
// pressing Enter after `for x in y:` left the cursor at column 0. Syntax colours still worked,
// because the tokenizer is loaded by a different hook. We register the configuration ourselves,
// at startup, before any editor exists.
//
// The rules mirror what VS Code does for Python:
// - after a line ending in ':' (ignoring a trailing comment): indent one level;
// - after return / pass / raise / break / continue: go back one level;
// - Enter between brackets, e.g. `foo(|)`: put the cursor indented on its own line;
// - otherwise: keep the current line's indentation.
import type * as Monaco from 'monaco-editor'

export function pythonLanguageConfiguration(monaco: typeof Monaco): Monaco.languages.LanguageConfiguration {
  const { IndentAction } = monaco.languages
  return {
    comments: { lineComment: '#', blockComment: ["'''", "'''"] },
    brackets: [['{', '}'], ['[', ']'], ['(', ')']],
    autoClosingPairs: [
      { open: '{', close: '}' },
      { open: '[', close: ']' },
      { open: '(', close: ')' },
      { open: '"', close: '"', notIn: ['string'] },
      { open: "'", close: "'", notIn: ['string', 'comment'] },
    ],
    surroundingPairs: [
      { open: '{', close: '}' },
      { open: '[', close: ']' },
      { open: '(', close: ')' },
      { open: '"', close: '"' },
      { open: "'", close: "'" },
    ],
    onEnterRules: [
      // A block opener: `def f():`, `for x in y:  # comment`, `else:`, `lambda` excluded by ':' at end.
      { beforeText: /:\s*(#.*)?$/, action: { indentAction: IndentAction.Indent } },
      // The block is finished after these statements.
      { beforeText: /^\s*(return|pass|raise|break|continue)\b.*$/, action: { indentAction: IndentAction.Outdent } },
    ],
    // Used while typing (Monaco's autoIndent 'full') and when pasting (autoIndentOnPaste, set in
    // monacoTheme.ts BENTO_EDITOR_OPTIONS). The important one is
    // decreaseIndentPattern: when a line you are typing becomes `else:` / `elif ...:` /
    // `except ...:` / `finally:`, Monaco moves it one level left of the block above it, so
    //     if x:
    //         y = 1
    //         else:      <- typed here (the cursor was still in the if-body)
    // snaps back under `if`. The pattern requires the ':' so typing `elsewhere = 1` or
    // `else_count` does not jump around half-way through the word.
    indentationRules: {
      increaseIndentPattern: /^\s*(class|def|async\s+def|if|elif|else|for|async\s+for|while|try|except|finally|with|async\s+with|match|case)\b.*:\s*(#.*)?$/,
      decreaseIndentPattern: /^\s*(elif\b.*|else|except\b.*|finally):\s*(#.*)?$/,
    },
    folding: { offSide: true },
  }
}

const INDENT = 4
const indentOf = (line: string) => (line.match(/^[ \t]*/)![0]).replace(/\t/g, ' '.repeat(INDENT)).length
const isBlank = (line: string) => !/\S/.test(line)

/**
 * Re-indent a pasted block (lines `first`..`last`, 0-based, of the editor's text after the paste)
 * so its lines after the first sit correctly under the first one, keeping their own nesting.
 * Returns the lines whose indentation must change, and to how many spaces.
 *
 * This finishes what Monaco's autoIndentOnPaste starts. Monaco places the first pasted line, then
 * shifts the rest so the second line lands where its indent rules say. But it stops early when
 * the first line was already at the right level and opens/closes no block (e.g. `total = 0`
 * pasted on an indented empty line), leaving everything after it where it was pasted, usually
 * column 0. The same steps, without that early stop:
 *   1. where should the second (non-blank) line go? one level deeper after a block opener
 *      (`for ...:`), one level shallower after return/pass/raise/break/continue, one level
 *      shallower if it is itself `else:`/`elif`/`except`/`finally:`, otherwise the same level;
 *   2. move every following pasted line by that same amount, so nested lines stay nested.
 * Running it after Monaco has already fixed a paste changes nothing (step 1 finds no gap), so
 * the two never move a block twice.
 */
export function pasteIndentEdits(lines: string[], first: number, last: number,
  cfg: Monaco.languages.LanguageConfiguration): { line: number; indent: number }[] {
  const ref = lines[first]
  let next = first + 1
  while (next <= last && isBlank(lines[next])) next++
  if (next > last || isBlank(ref)) return []
  const opens = cfg.indentationRules!.increaseIndentPattern.test(ref)
  const ends = cfg.onEnterRules![1].beforeText.test(ref)
  // `else:` after `return 1` is one step left, not two: both rules describe the same dedent.
  const closes = cfg.indentationRules!.decreaseIndentPattern.test(lines[next])
  const want = indentOf(ref) + (opens ? INDENT : 0) - (closes || ends ? INDENT : 0)
  const shift = Math.max(0, want) - indentOf(lines[next])
  if (!shift) return []
  const edits: { line: number; indent: number }[] = []
  for (let i = next; i <= last; i++) {
    if (isBlank(lines[i])) continue
    edits.push({ line: i, indent: Math.max(0, indentOf(lines[i]) + shift) })
  }
  return edits
}

/** Apply pasteIndentEdits after every multi-line paste into a Python editor (REQ-EDIT-08). */
function reindentPastes(monaco: typeof Monaco, editor: Monaco.editor.ICodeEditor) {
  const cfg = pythonLanguageConfiguration(monaco)
  editor.onDidPaste(({ range }) => {
    // A microtask later, so Monaco's own paste re-indent (a listener on the same event) is done
    // whichever listener was registered first.
    queueMicrotask(() => {
      const model = editor.getModel()
      if (!model || model.getLanguageId() !== 'python' || range.startLineNumber === range.endLineNumber) return
      const edits = pasteIndentEdits(model.getLinesContent(), range.startLineNumber - 1, range.endLineNumber - 1, cfg)
      if (!edits.length) return
      editor.pushUndoStop() // Ctrl+Z first undoes the re-indent, then the paste, as in Monaco
      editor.executeEdits('python-paste-indent', edits.map(({ line, indent }) => ({
        range: new monaco.Range(line + 1, 1, line + 1, (model.getLineContent(line + 1).match(/^[ \t]*/)![0]).length + 1),
        text: ' '.repeat(indent),
      })))
      editor.pushUndoStop()
    })
  })
}

let registered = false
export function registerPythonEditing(monaco: typeof Monaco) {
  if (registered) return
  registered = true
  monaco.editor.onDidCreateEditor((editor) => reindentPastes(monaco, editor))
  const apply = () => monaco.languages.setLanguageConfiguration('python', pythonLanguageConfiguration(monaco))
  apply()
  // Monaco's own (simpler) Python configuration is registered lazily when an editor first uses
  // Python, and the latest registration wins, so it would replace ours (losing the outdent after
  // 'return'). Re-apply ours once that has happened: Monaco's handler awaits the same lazy module,
  // so waiting for it plus one task puts ours last.
  monaco.languages.onLanguageEncountered('python', async () => {
    // @ts-expect-error -- Monaco's internal language module has no type declarations
    await import('monaco-editor/languages/definitions/python/python.js').catch(() => undefined)
    setTimeout(apply, 0)
  })
}
