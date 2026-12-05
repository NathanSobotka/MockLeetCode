// The Monaco code editor, loaded only when a page actually shows one.
//
// Monaco is most of the app's JavaScript (~3 MB). It used to be imported in main.ts, so every
// page (Dashboard, Progress, ...) downloaded and parsed it. Now the Workspace and the LLD
// composer use <CodeEditor>, an async component: Vue fetches monacoSetup.ts and Monaco the
// first time one is rendered, runs the setup once, and caches it afterwards.
import { defineAsyncComponent } from 'vue'

export const CodeEditor = defineAsyncComponent(() => import('./monacoSetup'))
