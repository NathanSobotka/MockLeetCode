import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'dashboard', component: () => import('@/views/DashboardView.vue') },
    { path: '/progress', name: 'progress', component: () => import('@/views/ProgressView.vue') },
    { path: '/problems', name: 'problems', component: () => import('@/views/ProblemListView.vue') },
    {
      path: '/problems/:slug',
      name: 'workspace',
      component: () => import('@/views/WorkspaceView.vue'),
      props: true,
    },
    { path: '/interview-prep', name: 'interview-prep', component: () => import('@/views/InterviewPrepView.vue') },
    { path: '/roadmap', name: 'roadmap', component: () => import('@/views/RoadmapView.vue') },
    { path: '/history', name: 'history', component: () => import('@/views/HistoryView.vue') },
    { path: '/learn/:slug', name: 'learn', component: () => import('@/views/LearnView.vue') },
    { path: '/settings', name: 'settings', component: () => import('@/views/SettingsView.vue') },
    { path: '/lld', name: 'lld', component: () => import('@/views/LldListView.vue') },
    {
      path: '/lld/:slug',
      name: 'lld-workspace',
      component: () => import('@/views/LldWorkspaceView.vue'),
      props: true,
    },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue') },
  ],
})
