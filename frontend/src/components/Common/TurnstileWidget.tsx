import { useEffect, useRef, useState } from "react"

type TurnstileRenderOptions = {
  sitekey: string
  callback: (token: string) => void
  "error-callback": () => void
  "expired-callback": () => void
}

type TurnstileApi = {
  render: (container: HTMLElement, options: TurnstileRenderOptions) => string
  remove: (widgetId: string) => void
}

declare global {
  interface Window {
    turnstile?: TurnstileApi
  }
}

let turnstileScriptPromise: Promise<TurnstileApi> | undefined

function loadTurnstile(): Promise<TurnstileApi> {
  if (window.turnstile) {
    return Promise.resolve(window.turnstile)
  }

  if (turnstileScriptPromise) {
    return turnstileScriptPromise
  }

  const scriptPromise = new Promise<TurnstileApi>((resolve, reject) => {
    const script = document.createElement("script")
    script.src =
      "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"
    script.async = true
    script.defer = true
    script.onload = () => {
      if (window.turnstile) {
        resolve(window.turnstile)
      } else {
        reject(new Error("Turnstile loaded without its API"))
      }
    }
    script.onerror = () => reject(new Error("Turnstile failed to load"))
    document.head.appendChild(script)
  }).catch((error: unknown) => {
    turnstileScriptPromise = undefined
    throw error
  })
  turnstileScriptPromise = scriptPromise

  return scriptPromise
}

type TurnstileWidgetProps = {
  siteKey: string
  onToken: (token: string | null) => void
}

export function TurnstileWidget({ siteKey, onToken }: TurnstileWidgetProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [loadFailed, setLoadFailed] = useState(false)
  const [verificationFailed, setVerificationFailed] = useState(false)

  useEffect(() => {
    let active = true
    let widgetId: string | undefined

    void loadTurnstile()
      .then((turnstile) => {
        if (!active || !containerRef.current) return

        widgetId = turnstile.render(containerRef.current, {
          sitekey: siteKey,
          callback: (token) => {
            setVerificationFailed(false)
            onToken(token)
          },
          "error-callback": () => {
            setVerificationFailed(true)
            onToken(null)
          },
          "expired-callback": () => {
            setVerificationFailed(true)
            onToken(null)
          },
        })
      })
      .catch(() => {
        if (active) setLoadFailed(true)
      })

    return () => {
      active = false
      if (widgetId) window.turnstile?.remove(widgetId)
    }
  }, [onToken, siteKey])

  return (
    <div aria-live="polite">
      <div ref={containerRef} />
      {loadFailed && (
        <p role="alert" className="text-sm text-destructive">
          Could not load the security check. Refresh and try again.
        </p>
      )}
      {verificationFailed && (
        <p role="alert" className="text-sm text-destructive">
          The security check expired or failed. Please try again.
        </p>
      )}
    </div>
  )
}
