import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useMemo, useState } from "react"

import type {
  ResearchJobPublic,
  ResearchJobsPublic,
  WatchlistCreate,
  WatchlistPublic,
} from "@/client"
import { newsApi, streamResearchJob } from "@/features/news/api"
import useCustomToast from "@/hooks/useCustomToast"

const watchlistsKey = ["news-watchlists"] as const
const jobsKey = (watchlistId: string) =>
  ["news-research-jobs", watchlistId] as const
const findingsKey = (jobId: string) => ["news-findings", jobId] as const

function isJobActive(job: ResearchJobPublic) {
  return job.status === "queued" || job.status === "running"
}

export function useNewsWorkspace() {
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const [selectedWatchlistId, setSelectedWatchlistId] = useState<string>()
  const [selectedJobId, setSelectedJobId] = useState<string>()
  const [failedStreamJobId, setFailedStreamJobId] = useState<string>()

  const watchlistsQuery = useQuery({
    queryKey: watchlistsKey,
    queryFn: newsApi.listWatchlists,
  })
  const watchlists = watchlistsQuery.data?.data ?? []
  const selectedWatchlist =
    watchlists.find((watchlist) => watchlist.id === selectedWatchlistId) ??
    watchlists[0]
  const selectedWatchlistForJobs = selectedWatchlist?.id

  const jobsQuery = useQuery({
    queryKey: jobsKey(selectedWatchlistForJobs ?? ""),
    queryFn: () => {
      if (!selectedWatchlistForJobs) {
        throw new Error("Select a watchlist to load research")
      }
      return newsApi.listJobs(selectedWatchlistForJobs)
    },
    enabled: Boolean(selectedWatchlistForJobs),
    refetchInterval: (query) => {
      const hasActiveJob = query.state.data?.data.some(isJobActive) ?? false
      if (!hasActiveJob) return false
      const currentSelected =
        query.state.data?.data.find((job) => job.id === selectedJobId) ??
        query.state.data?.data[0]
      // Rely on SSE while it is connected for the active selected job; fall back to polling on failure or for background jobs.
      if (
        currentSelected &&
        isJobActive(currentSelected) &&
        failedStreamJobId !== currentSelected.id
      ) {
        return false
      }
      return 5000
    },
  })
  const jobs = jobsQuery.data?.data ?? []
  const selectedJob = jobs.find((job) => job.id === selectedJobId) ?? jobs[0]
  const selectedJobForFindings = selectedJob?.id
  const activeJobIdForStream =
    selectedJob && isJobActive(selectedJob) ? selectedJob.id : undefined
  const shouldPollFindings = Boolean(
    selectedJob &&
      isJobActive(selectedJob) &&
      failedStreamJobId === selectedJob.id,
  )

  const findingsQuery = useQuery({
    queryKey: findingsKey(selectedJobForFindings ?? ""),
    queryFn: () => {
      if (!selectedJobForFindings) {
        throw new Error("Select a research job to load findings")
      }
      return newsApi.listFindings(selectedJobForFindings)
    },
    enabled: Boolean(selectedJobForFindings),
    refetchInterval: shouldPollFindings ? 5000 : false,
  })

  const createMutation = useMutation({
    mutationFn: (input: WatchlistCreate) => newsApi.createWatchlist(input),
    onSuccess: async (created) => {
      showSuccessToast("Watchlist created")
      setSelectedWatchlistId(created.id)
      setSelectedJobId(undefined)
      await queryClient.invalidateQueries({ queryKey: watchlistsKey })
    },
    onError: (error) =>
      showErrorToast(
        error instanceof Error ? error.message : "Could not create watchlist",
      ),
  })

  const updateMutation = useMutation({
    mutationFn: ({
      id,
      input,
    }: {
      id: string
      input: Partial<WatchlistCreate>
    }) => newsApi.updateWatchlist(id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: watchlistsKey }),
    onError: (error) =>
      showErrorToast(
        error instanceof Error ? error.message : "Could not update watchlist",
      ),
  })

  const deleteMutation = useMutation({
    mutationFn: newsApi.deleteWatchlist,
    onSuccess: async (_result, deletedId) => {
      showSuccessToast("Watchlist deleted")
      if (selectedWatchlistId === deletedId) {
        setSelectedWatchlistId(undefined)
        setSelectedJobId(undefined)
      }
      await queryClient.invalidateQueries({ queryKey: watchlistsKey })
    },
    onError: (error) =>
      showErrorToast(
        error instanceof Error ? error.message : "Could not delete watchlist",
      ),
  })

  const researchMutation = useMutation({
    mutationFn: newsApi.startResearch,
    onSuccess: async (job) => {
      setSelectedJobId(job.id)
      await queryClient.invalidateQueries({
        queryKey: jobsKey(job.watchlist_id),
      })
    },
    onError: (error) =>
      showErrorToast(
        error instanceof Error ? error.message : "Could not start research",
      ),
  })

  useEffect(() => {
    if (!activeJobIdForStream) return

    const controller = new AbortController()
    let sawTerminalStatus = false
    let lastInvalidatedProgress = 0
    void streamResearchJob(
      activeJobIdForStream,
      controller.signal,
      (updatedJob) => {
        setFailedStreamJobId((current) =>
          current === updatedJob.id ? undefined : current,
        )
        queryClient.setQueryData(
          jobsKey(updatedJob.watchlist_id),
          (current: ResearchJobsPublic | undefined) => {
            if (!current) return current
            const exists = current.data.some((job) => job.id === updatedJob.id)
            return {
              ...current,
              data: exists
                ? current.data.map((job) =>
                    job.id === updatedJob.id ? updatedJob : job,
                  )
                : [updatedJob, ...current.data],
            }
          },
        )
        if (!isJobActive(updatedJob)) {
          sawTerminalStatus = true
          void queryClient.invalidateQueries({
            queryKey: findingsKey(updatedJob.id),
          })
        } else if (
          updatedJob.progress > 45 &&
          updatedJob.progress > lastInvalidatedProgress
        ) {
          lastInvalidatedProgress = updatedJob.progress
          void queryClient.invalidateQueries({
            queryKey: findingsKey(updatedJob.id),
          })
        }
      },
    )
      .then(() => {
        if (!controller.signal.aborted && !sawTerminalStatus) {
          setFailedStreamJobId(activeJobIdForStream)
        }
      })
      .catch((error: unknown) => {
        if (
          error instanceof Error &&
          error.name !== "AbortError" &&
          !controller.signal.aborted
        ) {
          setFailedStreamJobId(activeJobIdForStream)
          showErrorToast(`${error.message}. Status will continue refreshing.`)
        }
      })

    return () => controller.abort()
  }, [activeJobIdForStream, queryClient, showErrorToast])

  const findings = findingsQuery.data?.data ?? []
  const mostRecentFindingDate = useMemo(() => {
    const latest = findings.reduce<string | undefined>(
      (latestDate, finding) => {
        const currentDate = finding.published_at
        if (!currentDate) return latestDate
        if (!latestDate || new Date(currentDate) > new Date(latestDate)) {
          return currentDate
        }
        return latestDate
      },
      undefined,
    )
    if (!latest) return undefined
    return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
      new Date(latest),
    )
  }, [findings])

  return {
    watchlists,
    watchlistsQuery,
    selectedWatchlist,
    selectWatchlist: (watchlist: WatchlistPublic) => {
      setSelectedWatchlistId(watchlist.id)
      setSelectedJobId(undefined)
    },
    createWatchlist: (input: WatchlistCreate) =>
      createMutation.mutateAsync(input),
    isCreatingWatchlist: createMutation.isPending,
    updateWatchlist: (watchlistId: string, input: Partial<WatchlistCreate>) =>
      updateMutation.mutate({ id: watchlistId, input }),
    updatingWatchlistId: updateMutation.isPending
      ? updateMutation.variables?.id
      : undefined,
    deleteWatchlist: (watchlistId: string) =>
      deleteMutation.mutate(watchlistId),
    deletingWatchlistId: deleteMutation.isPending
      ? deleteMutation.variables
      : undefined,
    jobs,
    jobsQuery,
    selectedJob,
    selectJob: (jobId: string) => setSelectedJobId(jobId),
    findings,
    findingsQuery,
    mostRecentFindingDate,
    startResearch: () =>
      selectedWatchlist && researchMutation.mutate(selectedWatchlist.id),
    isStartingResearch: researchMutation.isPending,
  }
}
