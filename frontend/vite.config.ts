import path from "node:path"
import { sentryVitePlugin } from "@sentry/bundler-plugins/vite"
import tailwindcss from "@tailwindcss/vite"
import { tanstackRouter } from "@tanstack/router-plugin/vite"
import react from "@vitejs/plugin-react-swc"
import { defineConfig, loadEnv } from "vite"

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), "")
  const sentryUploadOptions =
    env.SENTRY_ORG && env.SENTRY_PROJECT && env.SENTRY_AUTH_TOKEN
      ? {
          org: env.SENTRY_ORG,
          project: env.SENTRY_PROJECT,
          authToken: env.SENTRY_AUTH_TOKEN,
          sourcemaps: { delete: true },
        }
      : undefined

  if (command === "build" && env.VITE_SENTRY_DSN && !sentryUploadOptions) {
    throw new Error(
      "VITE_SENTRY_DSN requires SENTRY_ORG, SENTRY_PROJECT, and SENTRY_AUTH_TOKEN for source-map upload",
    )
  }

  return {
    build: {
      outDir: "../backend/app/frontend",
      emptyOutDir: true,
    },
    resolve: {
      alias: {
        "@": path.resolve(import.meta.dirname, "./src"),
      },
    },
    plugins: [
      tanstackRouter({
        target: "react",
        autoCodeSplitting: true,
      }),
      react(),
      tailwindcss(),
      ...(sentryUploadOptions ? [sentryVitePlugin(sentryUploadOptions)] : []),
    ],
  }
})
