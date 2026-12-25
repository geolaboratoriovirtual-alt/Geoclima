import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.svg', 'logo-mark.svg'],
      manifest: {
        name: 'Observatório Inteligente de Vulnerabilidades e Resiliência Climática do Brasil',
        short_name: 'Observatório Climático',
        description: 'Inteligência territorial para vulnerabilidades e resiliência climática no Brasil.',
        theme_color: '#173f35',
        background_color: '#f4f5f0',
        display: 'standalone',
        lang: 'pt-BR',
        start_url: '/',
        icons: [
          { src: '/pwa-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/pwa-512.png', sizes: '512x512', type: 'image/png' },
        ],
      },
      workbox: {
        navigateFallback: '/index.html',
        runtimeCaching: [
          {
            urlPattern: /\/api\/v1\/territories\/(states|regions)$/,
            handler: 'StaleWhileRevalidate',
            options: { cacheName: 'territory-catalog', expiration: { maxEntries: 8, maxAgeSeconds: 86400 } },
          },
          {
            urlPattern: /\/api\/v1\/territories\/.*geojson/,
            handler: 'CacheFirst',
            options: { cacheName: 'selected-geometries', expiration: { maxEntries: 12, maxAgeSeconds: 604800 } },
          },
        ],
      },
    }),
  ],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { proxy: { '/api': 'http://localhost:8000', '/health': 'http://localhost:8000' } },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          maps: ['maplibre-gl'],
          charts: ['recharts'],
        },
      },
    },
  },
})
