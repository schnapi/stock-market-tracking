import { Activity, CircleCheck, CircleX, LoaderCircle } from "lucide-react"
import type { ResearchJobPublic } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { cn } from "@/lib/utils"

type ResearchProgressProps = {
  job: ResearchJobPublic
}

const statusLabels: Record<ResearchJobPublic["status"], string> = {
  queued: "Queued",
  running: "Researching",
  completed: "Complete",
  failed: "Failed",
}

export function ResearchProgress({ job }: ResearchProgressProps) {
  const isActive = job.status === "queued" || job.status === "running"
  const StatusIcon =
    job.status === "completed"
      ? CircleCheck
      : job.status === "failed"
        ? CircleX
        : isActive
          ? LoaderCircle
          : Activity

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle className="text-base">Research activity</CardTitle>
            <p className="text-muted-foreground text-sm">
              {job.status === "queued"
                ? "Your request is waiting to start."
                : job.status === "running"
                  ? "Finding and summarizing recent stories."
                  : job.status === "failed"
                    ? (job.error ?? "Research could not be completed.")
                    : `Collected ${job.result_count} ${job.result_count === 1 ? "story" : "stories"}.`}
            </p>
          </div>
          <Badge
            variant={job.status === "failed" ? "destructive" : "secondary"}
            className="shrink-0"
          >
            <StatusIcon
              className={cn("size-3.5", isActive && "animate-spin")}
            />
            {statusLabels[job.status]}
          </Badge>
        </div>
      </CardHeader>
      <CardContent>
        <div
          className="h-2 overflow-hidden rounded-full bg-muted"
          role="progressbar"
          aria-label="Research progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={job.progress}
        >
          <div
            className={cn(
              "h-full rounded-full bg-primary transition-[width] duration-500",
              job.status === "failed" && "bg-destructive",
            )}
            style={{ width: `${job.progress}%` }}
          />
        </div>
        <div className="text-muted-foreground mt-2 flex justify-between text-xs">
          <span>{isActive ? "Live updates" : "Finished"}</span>
          <span>{job.progress}%</span>
        </div>
      </CardContent>
    </Card>
  )
}
