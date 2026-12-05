// The one Vue Query cache, shared by main.ts (the plugin) and api/client.ts (write hook).
import { QueryClient } from '@tanstack/vue-query'

export const queryClient = new QueryClient({
  defaultOptions: {
    // staleTime: data younger than 30 s is reused when you navigate back to a page instead of
    // being refetched. Any successful write marks everything stale (see request() in client.ts),
    // so the cache never hides a change you just made.
    queries: { refetchOnWindowFocus: false, retry: 1, staleTime: 30_000 },
  },
})
