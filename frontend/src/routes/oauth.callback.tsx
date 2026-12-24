import { createFileRoute, redirect } from "@tanstack/react-router"

import { saveAccessToken } from "@/lib/auth"

export const Route = createFileRoute("/oauth/callback")({
  beforeLoad: () => {
    const token = new URLSearchParams(window.location.hash.slice(1)).get(
      "access_token",
    )
    if (!token) {
      throw redirect({ to: "/login" })
    }

    window.history.replaceState(null, "", window.location.pathname)
    saveAccessToken(token)
    throw redirect({ to: "/" })
  },
  component: () => <p>Completing Google sign-in...</p>,
})
