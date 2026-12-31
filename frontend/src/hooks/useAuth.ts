import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"

import {
  type Body_login_login_access_token as AccessToken,
  LoginService,
  type UserPublic,
  type UserRegister,
  UsersService,
} from "@/client"
import { client } from "@/client/client.gen"
import { clearAccessToken, getAccessToken, saveAccessToken } from "@/lib/auth"
import { handleError } from "@/utils"
import useCustomToast from "./useCustomToast"

const isLoggedIn = () => {
  return getAccessToken() !== null
}

type SignUpInput = {
  data: UserRegister
  turnstileToken: string | null
}

type LoginInput = {
  data: AccessToken
  turnstileToken: string | null
}

const useAuth = () => {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()

  const { data: user } = useQuery<UserPublic | null, Error>({
    queryKey: ["currentUser"],
    queryFn: async () => (await UsersService.readUserMe()).data,
    enabled: isLoggedIn(),
    retry: false,
  })

  const signUpMutation = useMutation({
    mutationFn: ({ data, turnstileToken }: SignUpInput) =>
      UsersService.registerUser({
        body: data,
        headers: turnstileToken
          ? { "X-Turnstile-Token": turnstileToken }
          : undefined,
      }),
    onSuccess: () => {
      navigate({ to: "/login" })
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["users"] })
    },
  })

  const login = async ({ data, turnstileToken }: LoginInput) => {
    const response = await LoginService.loginAccessToken({
      body: data,
      headers: turnstileToken
        ? { "X-Turnstile-Token": turnstileToken }
        : undefined,
    })
    saveAccessToken(response.data.access_token)
  }

  const loginMutation = useMutation({
    mutationFn: login,
    onSuccess: () => {
      navigate({ to: "/" })
    },
    onError: handleError.bind(showErrorToast),
  })

  const googleLoginMutation = useMutation({
    mutationFn: async () => {
      const response = await fetch(
        client.buildUrl({ url: "/api/v1/login/google/authorize" }),
        { credentials: "include" },
      )

      if (!response.ok) {
        const body: unknown = await response.json().catch(() => undefined)
        const detail =
          body && typeof body === "object" && "detail" in body
            ? body.detail
            : undefined
        throw new Error(
          typeof detail === "string"
            ? detail
            : "Could not start Google sign-in",
        )
      }

      const body: unknown = await response.json()
      if (
        typeof body !== "object" ||
        body === null ||
        !("authorization_url" in body) ||
        typeof body.authorization_url !== "string"
      ) {
        throw new Error("Invalid Google sign-in response")
      }
      return body.authorization_url
    },
    onSuccess: (authorizationUrl) => window.location.assign(authorizationUrl),
    onError: handleError.bind(showErrorToast),
  })

  const logout = () => {
    clearAccessToken()
    navigate({ to: "/login" })
  }

  return {
    signUpMutation,
    loginMutation,
    googleLoginMutation,
    logout,
    user,
  }
}

export { isLoggedIn }
export default useAuth
