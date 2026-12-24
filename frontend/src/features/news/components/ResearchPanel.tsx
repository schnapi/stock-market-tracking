import {
  Activity,
  ArrowUpRight,
  Newspaper,
  RefreshCw,
  Search,
  Sparkles,
} from "lucide-react"
import type {
  NewsFindingPublic,
  ResearchJobPublic,
  WatchlistPublic,
} from "@/client"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"

import { NewsFindingCard } from "./NewsFindingCard"
import { ResearchProgress } from "./ResearchProgress"

type ResearchPanelProps = {
  watchlist?: WatchlistPublic
  jobs: ResearchJobPublic[]
  selectedJob?: ResearchJobPublic
  findings: NewsFindingPublic[]
  mostRecentFindingDate?: string
  isLoadingFindings: boolean
  findingsError?: string
  jobsError?: string
  isStartingResearch: boolean
  onStartResearch: () => void
  onSelectJob: (jobId: string) => void
  onRetryFindings: () => void
  onRetryJobs: () => void
}

export function ResearchPanel({
  watchlist,
  jobs,
  selectedJob,
  findings,
  mostRecentFindingDate,
  isLoadingFindings,
  findingsError,
  jobsError,
  isStartingResearch,
  onStartResearch,
  onSelectJob,
  onRetryFindings,
  onRetryJobs,
}: ResearchPanelProps) {
  if (!watchlist) {
    return (
      <Card className="flex min-h-72 flex-col items-center justify-center border-dashed text-center">
        <div className="mb-4 rounded-full bg-muted p-4">
          <Newspaper className="size-8 text-muted-foreground" />
        </div>
        <CardTitle>No topic selected</CardTitle>
        <CardDescription className="mt-2 max-w-sm">
          Create a watchlist or choose one from the left to see recent research
          and summaries.
        </CardDescription>
      </Card>
    )
  }

  const canStartResearch =
    watchlist.is_active &&
    !isStartingResearch &&
    !(selectedJob && isJobActive(selectedJob))

  return (
    <div className="min-w-0 space-y-5">
      <Card>
        <CardContent className="flex flex-col gap-5 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="truncate text-xl font-semibold">
                {watchlist.name}
              </h2>
              {!watchlist.is_active && (
                <span className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">
                  Paused
                </span>
              )}
            </div>
            <p className="mt-1 truncate text-sm text-muted-foreground">
              Searching for “{watchlist.query}”
            </p>
            {watchlist.description && (
              <p className="mt-2 text-xs text-muted-foreground">
                {watchlist.description}
              </p>
            )}
          </div>
          <Button
            className="shrink-0"
            disabled={!canStartResearch}
            onClick={onStartResearch}
          >
            {isStartingResearch ? (
              <RefreshCw className="animate-spin" />
            ) : (
              <Search />
            )}
            Research now
          </Button>
        </CardContent>
      </Card>

      {jobsError && (
        <Card>
          <CardContent className="flex items-center justify-between gap-3 p-4 text-sm">
            <span className="text-destructive">
              Could not load research history: {jobsError}
            </span>
            <Button size="sm" variant="outline" onClick={onRetryJobs}>
              Retry
            </Button>
          </CardContent>
        </Card>
      )}

      {selectedJob && <ResearchProgress job={selectedJob} />}

      {selectedJob && findings.length > 0 && (
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Latest findings</h2>
            <p className="text-muted-foreground text-sm">
              {findings.length} {findings.length === 1 ? "story" : "stories"}
              {mostRecentFindingDate && ` · Latest ${mostRecentFindingDate}`}
            </p>
          </div>
          <span className="hidden items-center gap-1 text-xs text-muted-foreground sm:inline-flex">
            <Activity className="size-3.5" />
            Ranked by relevance
          </span>
        </div>
      )}

      {isLoadingFindings && selectedJob && (
        <div className="space-y-3">
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      )}

      {findingsError && (
        <Card>
          <CardContent className="flex items-center justify-between gap-3 p-4 text-sm">
            <span className="text-destructive">
              Could not load news: {findingsError}
            </span>
            <Button size="sm" variant="outline" onClick={onRetryFindings}>
              Retry
            </Button>
          </CardContent>
        </Card>
      )}

      {findings.length > 0 && (
        <div className="grid gap-3 xl:grid-cols-2">
          {findings.map((finding) => (
            <NewsFindingCard key={finding.id} finding={finding} />
          ))}
        </div>
      )}

      {selectedJob?.status === "completed" &&
        findings.length === 0 &&
        !isLoadingFindings && (
          <Card className="border-dashed">
            <CardContent className="flex flex-col items-center px-6 py-10 text-center">
              <div className="mb-3 rounded-full bg-muted p-3">
                <Newspaper className="size-6 text-muted-foreground" />
              </div>
              <p className="font-medium">No stories found this time</p>
              <p className="text-muted-foreground mt-1 max-w-md text-sm">
                Try broadening the search query or running research again later.
              </p>
            </CardContent>
          </Card>
        )}

      {!selectedJob && (
        <Card className="border-dashed">
          <CardContent className="flex flex-col items-center px-6 py-10 text-center">
            <div className="mb-3 rounded-full bg-primary/10 p-3 text-primary">
              <Sparkles className="size-6" />
            </div>
            <p className="font-medium">Ready to research</p>
            <p className="text-muted-foreground mt-1 max-w-md text-sm">
              Run a search to find current coverage from news sources. You’ll
              see progress here while stories are collected.
            </p>
            <Button
              className="mt-4"
              variant="outline"
              disabled={!canStartResearch}
              onClick={onStartResearch}
            >
              <Search />
              Start first research
            </Button>
          </CardContent>
        </Card>
      )}

      {jobs.length > 1 && (
        <section className="space-y-2">
          <h3 className="text-sm font-semibold">Previous research</h3>
          <div className="flex flex-wrap gap-2">
            {jobs.slice(1).map((job) => (
              <Button
                key={job.id}
                variant={selectedJob?.id === job.id ? "secondary" : "outline"}
                size="sm"
                onClick={() => onSelectJob(job.id)}
              >
                {new Intl.DateTimeFormat(undefined, {
                  dateStyle: "medium",
                  timeStyle: "short",
                }).format(new Date(job.created_at))}
                <span className="text-muted-foreground">
                  {job.result_count} results
                </span>
                <ArrowUpRight className="size-3" />
              </Button>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

function isJobActive(job: ResearchJobPublic) {
  return job.status === "queued" || job.status === "running"
}
