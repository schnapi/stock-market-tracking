import { AlertCircle, Search } from "lucide-react"
import type { WatchlistCreate, WatchlistPublic } from "@/client"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"

import { CreateWatchlistDialog } from "./CreateWatchlistDialog"
import { WatchlistCard } from "./WatchlistCard"

type WatchlistsPanelProps = {
  watchlists: WatchlistPublic[]
  selectedWatchlist?: WatchlistPublic
  isLoading: boolean
  error?: string
  isCreating: boolean
  updatingWatchlistId?: string
  deletingWatchlistId?: string
  onRetry: () => void
  onCreate: (input: WatchlistCreate) => Promise<void>
  onSelect: (watchlist: WatchlistPublic) => void
  onToggleActive: (watchlist: WatchlistPublic) => void
  onDelete: (watchlist: WatchlistPublic) => void
}

export function WatchlistsPanel({
  watchlists,
  selectedWatchlist,
  isLoading,
  error,
  isCreating,
  updatingWatchlistId,
  deletingWatchlistId,
  onRetry,
  onCreate,
  onSelect,
  onToggleActive,
  onDelete,
}: WatchlistsPanelProps) {
  return (
    <aside className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="font-semibold">Your watchlists</h2>
          <p className="text-muted-foreground text-xs">
            {watchlists.length} {watchlists.length === 1 ? "topic" : "topics"}{" "}
            tracked
          </p>
        </div>
        <CreateWatchlistDialog isPending={isCreating} onCreate={onCreate} />
      </div>

      {isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
      ) : error ? (
        <Card>
          <CardContent className="flex items-start gap-2 p-4 text-sm text-destructive">
            <AlertCircle className="mt-0.5 size-4 shrink-0" />
            <span>
              {error}
              <button
                type="button"
                className="ml-1 underline"
                onClick={onRetry}
              >
                Retry
              </button>
            </span>
          </CardContent>
        </Card>
      ) : watchlists.length ? (
        <div className="space-y-2">
          {watchlists.map((watchlist) => (
            <WatchlistCard
              key={watchlist.id}
              watchlist={watchlist}
              selected={watchlist.id === selectedWatchlist?.id}
              onSelect={() => onSelect(watchlist)}
              onToggleActive={() => onToggleActive(watchlist)}
              onDelete={() => onDelete(watchlist)}
              isUpdating={updatingWatchlistId === watchlist.id}
              isDeleting={deletingWatchlistId === watchlist.id}
            />
          ))}
        </div>
      ) : (
        <Card className="border-dashed">
          <CardContent className="flex flex-col items-center px-6 py-8 text-center">
            <div className="mb-3 rounded-full bg-primary/10 p-3 text-primary">
              <Search className="size-5" />
            </div>
            <p className="font-medium">Start with a topic</p>
            <p className="text-muted-foreground mt-1 text-sm">
              Create a watchlist to start tracking market news.
            </p>
          </CardContent>
        </Card>
      )}
    </aside>
  )
}
