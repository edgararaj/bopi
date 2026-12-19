import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["favicon.svg"],
      manifest: {
        name: "Matchday",
        short_name: "Matchday",
        description: "Find streams for your saved football teams.",
        theme_color: "#101a18",
        background_color: "#101a18",
        display: "standalone",
        start_url: "/",
        icons: [
          {
            src: "/favicon.svg",
            sizes: "any",
            type: "image/svg+xml",
            purpose: "any maskable"
          }
        ]
      },
      workbox: {
        navigateFallback: "index.html",
        globPatterns: ["**/*.{js,css,html,svg,ico,png}"]
      }
    })
  ],
  test: {
    environment: "jsdom",
    environmentOptions: {
      jsdom: { url: "http://raspi.local:8080" }
    },
    setupFiles: ["./src/test/setup.ts"],
    restoreMocks: true,
    testTimeout: 15000
  }
});
