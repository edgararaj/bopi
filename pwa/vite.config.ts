import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["favicon.svg", "apple-touch-icon.png"],
      manifest: {
        name: "BOPI",
        short_name: "BOPI",
        description: "Remote controller for BOPI server",
        theme_color: "#0c0b0a",
        background_color: "#0c0b0a",
        display: "standalone",
        icons: [
          { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
          { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
          { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" }
        ],
        start_url: "/",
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
