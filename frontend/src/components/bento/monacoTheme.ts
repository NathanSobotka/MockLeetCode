// "bento" Monaco theme for the Workspace editor (colours from AppWorkspace.dc.html).
// Monaco's theme API takes hex colours only, so the rgba() values from the mockup are
// written as 8-digit hex (#RRGGBBAA): rgba(241,230,207,0.45) -> #F1E6CF73.
import type * as Monaco from 'monaco-editor'

export const BENTO_THEME = 'bento'

let defined = false
export function defineBentoTheme(monaco: typeof Monaco) {
  if (defined) return
  defined = true
  monaco.editor.defineTheme(BENTO_THEME, {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: '', foreground: 'F1E6CF' },
      { token: 'keyword', foreground: 'C8784E' },
      { token: 'comment', foreground: 'F1E6CF73' },
      { token: 'number', foreground: 'E8C48A' },
      { token: 'string', foreground: 'E8C48A' },
      { token: 'identifier', foreground: 'F1E6CF' },
      { token: 'type', foreground: 'F1E6CF' },
    ],
    colors: {
      'editor.background': '#00000000',
      'editor.foreground': '#F1E6CF',
      'editorLineNumber.foreground': '#F1E6CF73',
      'editorLineNumber.activeForeground': '#F1E6CF73',
      'editor.selectionBackground': '#6D001A99',
      'editor.lineHighlightBackground': '#00000000',
      'editor.lineHighlightBorder': '#00000000',
      'editorCursor.foreground': '#F1E6CF',
      'editorGutter.background': '#00000000',
      'minimap.background': '#00000000',
      // Brackets stay plain cream (Monaco otherwise paints them gold/purple/blue).
      'editorBracketHighlight.foreground1': '#F1E6CF',
      'editorBracketHighlight.foreground2': '#F1E6CF',
      'editorBracketHighlight.foreground3': '#F1E6CF',
      'editorBracketHighlight.unexpectedBracket.foreground': '#C8784E',
    },
  })
}

export const BENTO_EDITOR_OPTIONS = {
  fontFamily: "'JetBrains Mono', Consolas, monospace",
  fontSize: 14,
  lineHeight: 24.5,
  minimap: { enabled: false },
  renderLineHighlight: 'none' as const,
  scrollBeyondLastLine: false,
  padding: { top: 18 },
  // The mockup's editor is plain: no coloured bracket pairs, indent guides, fold arrows or
  // overview ruler. The gutter is narrowed to match its 22px number column + 16px gap.
  bracketPairColorization: { enabled: false },
  guides: { indentation: false },
  matchBrackets: 'never' as const,
  folding: false,
  glyphMargin: false,
  lineNumbersMinChars: 3,
  lineDecorationsWidth: 16,
  overviewRulerLanes: 0,
  overviewRulerBorder: false,
  hideCursorInOverviewRuler: true,
  // 'full' applies the language's indent rules (indent after 'for ...:', outdent after 'return'),
  // like VS Code. This build otherwise used 'brackets', which ignores those rules entirely.
  autoIndent: 'full' as const,
  // Re-indent pasted code with the same rules: a block copied with no indentation lands at the
  // cursor's level and keeps its own nesting (REQ-EDIT-08). Off by default in Monaco (and in VS
  // Code), and 'full' alone doesn't turn it on: only the first pasted line was placed, the rest
  // stayed at column 0. Languages without indent rules (SQL) are left as pasted.
  autoIndentOnPaste: true,
  scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
}
