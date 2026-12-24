import { Sparkles } from "lucide-react"

import { useNewsWorkspace } from "@/features/news/hooks/useNewsWorkspace"

import { ResearchPanel } from "./ResearchPanel"
import { WatchlistsPanel } from "./WatchlistsPanel"

export function NewsWorkspace() {
  const workspace = useNewsWorkspace()

  function handleDeleteWatchlist(id: string) {
    if (window.confirm("Delete this watchlist and its research history?")) {
      workspace.deleteWatchlist(id)
    }
  }

  return (
    <div className="space-y-7">
      <section className="relative overflow-hidden rounded-2xl border bg-linear-to-br from-card via-card to-primary/10 p-6 md:p-8">
        <div className="absolute -right-10 -top-14 size-56 rounded-full bg-primary/10 blur-3xl" />
        <div className="relative flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
          <div className="max-w-2xl">
            <div className="mb-3 inline-flex items-center gap-2 rounded-full border bg-background/70 px-3 py-1 text-xs font-medium text-muted-foreground">
              <Sparkles className="size-3.5 text-primary" />
              AI-assisted market intelligence
            </div>
            <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">
              News radar
            </h1>
            <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted-foreground md:text-base">
              Follow companies and industries that matter to you. Discover
              recent reporting, get concise summaries, and go straight to the
              original source.
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span className="relative flex size-2">
              <span className="absolute inline-flex size-full animate-ping rounded-full bg-emerald-500 opacity-40" />
              <span className="relative inline-flex size-2 rounded-full bg-emerald-500" />
            </span>
            Source links included with every finding
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
        <WatchlistsPanel
          watchlists={workspace.watchlists}
          selectedWatchlist={workspace.selectedWatchlist}
          isLoading={workspace.watchlistsQuery.isLoading}
          error={
            workspace.watchlistsQuery.isError
              ? workspace.watchlistsQuery.error.message
              : undefined
          }
          isCreating={workspace.isCreatingWatchlist}
          updatingWatchlistId={workspace.updatingWatchlistId}
          deletingWatchlistId={workspace.deletingWatchlistId}
          onRetry={() => void workspace.watchlistsQuery.refetch()}
          onCreate={async (input) => {
            await workspace.createWatchlist(input)
          }}
          onSelect={workspace.selectWatchlist}
          onToggleActive={(watchlist) =>
            workspace.updateWatchlist(watchlist.id, {
              is_active: !watchlist.is_active,
            })
          }
          onDelete={(watchlist) => handleDeleteWatchlist(watchlist.id)}
        />
        <ResearchPanel
          watchlist={workspace.selectedWatchlist}
          jobs={workspace.jobs}
          selectedJob={workspace.selectedJob}
          findings={workspace.findings}
          mostRecentFindingDate={workspace.mostRecentFindingDate}
          isLoadingFindings={workspace.findingsQuery.isLoading}
          findingsError={
            workspace.findingsQuery.isError
              ? workspace.findingsQuery.error.message
              : undefined
          }
          jobsError={
            workspace.jobsQuery.isError
              ? workspace.jobsQuery.error.message
              : undefined
          }
          isStartingResearch={workspace.isStartingResearch}
          onStartResearch={() => workspace.startResearch()}
          onSelectJob={workspace.selectJob}
          onRetryFindings={() => void workspace.findingsQuery.refetch()}
          onRetryJobs={() => void workspace.jobsQuery.refetch()}
        />
      </div>
    </div>
  )
}
