import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { mount } from '@vue/test-utils'
import type { Component } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

/** Mount a page with a fresh query cache (no retries, so errors show at once)
 * and an in-memory router at `path`. Returns the wrapper and the router. */
export async function mountPage(page: Component, path = '/', props: Record<string, unknown> = {}) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:any(.*)*', component: { template: '<div />' } }],
  })
  await router.push(path)
  await router.isReady()
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const w = mount(page, { props, global: { plugins: [router, [VueQueryPlugin, { queryClient }]] } })
  return { w, router }
}
