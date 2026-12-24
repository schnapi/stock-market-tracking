const ACCESS_TOKEN_KEY = "access_token"

export function getAccessToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY)
}

export function saveAccessToken(token: string) {
  localStorage.setItem(ACCESS_TOKEN_KEY, token)
}

export function clearAccessToken() {
  localStorage.removeItem(ACCESS_TOKEN_KEY)
}

export function handleUnauthorizedStatus(status?: number) {
  if (status === 401) {
    clearAccessToken()
    if (window.location.pathname !== "/login") {
      window.location.replace("/login")
    }
  }
}
