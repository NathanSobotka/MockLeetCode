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
    // Used while typing and when pasting (Monaco's autoIndent 'full'). The important one is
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

let registered = false
export function registerPythonEditing(monaco: typeof Monaco) {
  if (registered) return
  registered = true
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
