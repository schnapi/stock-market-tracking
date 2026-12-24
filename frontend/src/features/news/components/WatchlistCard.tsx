import {
  Check,
  Circle,
  MoreHorizontal,
  Pause,
  Play,
  Trash2,
} from "lucide-react"
import type { WatchlistPublic } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { cn } from "@/lib/utils"

type WatchlistCardProps = {
  watchlist: WatchlistPublic
  selected: boolean
  onSelect: () => void
  onToggleActive: () => void
  onDelete: () => void
  isUpdating: boolean
  isDeleting: boolean
}

export function WatchlistCard({
  watchlist,
  selected,
  onSelect,
  onToggleActive,
  onDelete,
  isUpdating,
  isDeleting,
}: WatchlistCardProps) {
  return (
    <Card
      className={cn(
        "transition-colors hover:border-primary/40",
        selected && "border-primary bg-primary/5 shadow-sm",
      )}
    >
      <CardContent className="flex items-start gap-3 p-4">
        <button
          type="button"
          aria-pressed={selected}
          onClick={onSelect}
          className="flex min-w-0 flex-1 items-start gap-3 text-left"
        >
          <span
            className={cn(
              "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg",
              selected ? "bg-primary text-primary-foreground" : "bg-muted",
            )}
          >
            {selected ? (
              <Check className="size-4" />
            ) : (
              <Circle className="size-3" />
            )}
          </span>
          <span className="min-w-0 flex-1">
            <span className="flex items-center gap-2">
              <span className="truncate text-sm font-semibold">
                {watchlist.name}
              </span>
              {!watchlist.is_active && (
                <span className="text-muted-foreground text-[10px] uppercase tracking-wide">
                  Paused
                </span>
              )}
            </span>
            <span className="text-muted-foreground mt-1 line-clamp-2 block text-xs">
              {watchlist.query}
            </span>
          </span>
        </button>
        <div className="flex shrink-0 gap-0.5">
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={
              watchlist.is_active ? "Pause watchlist" : "Resume watchlist"
            }
            disabled={isUpdating}
            onClick={onToggleActive}
          >
            {watchlist.is_active ? (
              <Pause className="size-3.5" />
            ) : (
              <Play className="size-3.5" />
            )}
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Delete watchlist"
            disabled={isDeleting}
            onClick={onDelete}
          >
            {isDeleting ? (
              <MoreHorizontal className="size-3.5 animate-pulse" />
            ) : (
              <Trash2 className="size-3.5 text-muted-foreground" />
            )}
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
