// Monaco set up exactly as main.ts used to do it, but in a module that only the lazy
// <CodeEditor> (codeEditor.ts) imports, so it lands in its own chunk.
import { loader, VueMonacoEditor } from '@guolao/vue-monaco-editor'
import * as monaco from 'monaco-editor'
import EditorWorker from 'monaco-editor/editor/editor.worker?worker'
import { registerPythonEditing } from './pythonEditing'

// Python and SQL need only the base editor worker (no TS/CSS/HTML/JSON language services).
self.MonacoEnvironment = { getWorker: () => new EditorWorker() }
// VS Code-style Python auto-indentation (see pythonEditing.ts for why we register it ourselves).
registerPythonEditing(monaco)
// Use this bundled copy; without it the library would download Monaco from a CDN.
loader.config({ monaco })

export default VueMonacoEditor
