import { AxiosError, type AxiosResponse } from "axios"

import {
  type ResearchJobPublic,
  ResearchService,
  type WatchlistCreate,
  WatchlistsService,
} from "@/client"
import { handleUnauthorizedStatus } from "@/lib/auth"

async function unwrapResponse<T>(
  responsePromise: Promise<AxiosResponse<T>>,
): Promise<T> {
  try {
    return (await responsePromise).data
  } catch (error) {
    if (error instanceof AxiosError) {
      handleUnauthorizedStatus(error.response?.status)
      const body: unknown = error.response?.data
      const detail =
        body && typeof body === "object" && "detail" in body
          ? body.detail
          : undefined
      throw new Error(typeof detail === "string" ? detail : error.message)
    }
    throw error
  }
}

export const newsApi = {
  listWatchlists: () =>
    unwrapResponse(
      WatchlistsService.readWatchlists({
        query: { skip: 0, limit: 100 },
      }),
    ),
  createWatchlist: (input: WatchlistCreate) =>
    unwrapResponse(WatchlistsService.createWatchlistRoute({ body: input })),
  updateWatchlist: (id: string, input: Partial<WatchlistCreate>) =>
    unwrapResponse(
      WatchlistsService.updateWatchlistRoute({
        path: { watchlist_id: id },
        body: input,
      }),
    ),
  deleteWatchlist: (id: string) =>
    unwrapResponse(
      WatchlistsService.deleteWatchlist({ path: { watchlist_id: id } }),
    ),
  listJobs: (watchlistId: string) =>
    unwrapResponse(
      ResearchService.readResearchJobs({
        query: { watchlist_id: watchlistId, skip: 0, limit: 20 },
      }),
    ),
  startResearch: (watchlistId: string) =>
    unwrapResponse(
      ResearchService.startResearchJob({
        path: { watchlist_id: watchlistId },
      }),
    ),
  listFindings: (jobId: string) =>
    unwrapResponse(
      ResearchService.readResearchFindings({
        path: { job_id: jobId },
        query: { skip: 0, limit: 100 },
      }),
    ),
}

const fetchResearchJobEvents: typeof fetch = async (input, init) => {
  const response = await fetch(input, init)
  handleUnauthorizedStatus(response.status)

  if (!response.ok) {
    const body: unknown = await response
      .clone()
      .json()
      .catch(() => null)
    const detail =
      body && typeof body === "object" && "detail" in body
        ? body.detail
        : undefined
    throw new Error(
      typeof detail === "string"
        ? detail
        : response.statusText || `Event stream failed (${response.status})`,
    )
  }

  if (!response.body) {
    throw new Error("The browser does not support streaming responses")
  }

  return response
}

export async function streamResearchJob(
  jobId: string,
  signal: AbortSignal,
  onJob: (job: ResearchJobPublic) => void,
) {
  const streamOptions = {
    path: { job_id: jobId },
    signal,
    sseMaxRetryAttempts: 1,
    onSseError: (error: unknown) => {
      throw error
    },
    fetch: fetchResearchJobEvents,
  }
  const { stream } = await ResearchService.streamResearchJob(streamOptions)
  for await (const event of stream) {
    onJob(event as ResearchJobPublic)
  }
}
