export default defineNuxtConfig({
  compatibilityDate: '2025-02-01',
  devtools: { enabled: false },
  modules: ['@nuxtjs/tailwindcss'],
  css: ['~/assets/css/main.css'],

  runtimeConfig: {
    apiBase: process.env.NUXT_API_BASE || 'http://127.0.0.1:8000',
    revalidateSecret: process.env.NUXT_REVALIDATE_SECRET || 'dev-revalidate-secret',
    public: {
      siteName: '素笺文学',
    },
  },

  app: {
    head: {
      htmlAttrs: { lang: 'zh-CN' },
      title: '素笺文学 · 安静阅读，自由写作',
      meta: [
        { charset: 'utf-8' },
        {
          name: 'viewport',
          content: 'width=device-width, initial-scale=1, maximum-scale=5, viewport-fit=cover',
        },
        {
          name: 'description',
          content: '轻量、纯粹的现代小说与文学阅读空间，收录单篇与连载集。',
        },
        { name: 'theme-color', content: '#faf8f5' },
      ],
    },
  },

  routeRules: {
    '/studio/**': { ssr: false },
    '/admin/**': { ssr: false },
    '/auth/**': { ssr: false },
  },
})
