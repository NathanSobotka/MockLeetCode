import { VueQueryPlugin } from '@tanstack/vue-query'
import { install as installMonaco } from '@guolao/vue-monaco-editor'
import * as monaco from 'monaco-editor'
import editorWorker from 'monaco-editor/editor/editor.worker?worker'
import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
// Fonts are bundled (latin subset only), so the app works offline and makes no requests
// to Google Fonts. Same faces and weights the mockups load from fonts.googleapis.com.
import '@fontsource/bebas-neue/latin-400.css'
import '@fontsource/inter/latin-400.css'
import '@fontsource/inter/latin-500.css'
import '@fontsource/inter/latin-600.css'
import '@fontsource/inter/latin-700.css'
import '@fontsource/jetbrains-mono/latin-400.css'
import '@fontsource/jetbrains-mono/latin-500.css'
import './style.css'

// Bundle Monaco locally (no CDN), so the editor works offline.
self.MonacoEnvironment = { getWorker: () => new editorWorker() }

createApp(App)
  .use(createPinia())
  .use(router)
  .use(VueQueryPlugin, {
    queryClientConfig: { defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } } },
  })
  .use(installMonaco, { monaco })
  .mount('#app')
