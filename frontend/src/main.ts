import { VueQueryPlugin } from '@tanstack/vue-query'
import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import { queryClient } from './api/queryClient'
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

// Monaco (the code editor) is bundled locally but loaded only on editor pages: see
// components/bento/codeEditor.ts.
createApp(App)
  .use(createPinia())
  .use(router)
  .use(VueQueryPlugin, { queryClient })
  .mount('#app')
