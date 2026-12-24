import { ArrowUpRight, CalendarDays, ExternalLink } from "lucide-react"
import type { NewsFindingPublic } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader } from "@/components/ui/card"

function formatDate(value: string | null | undefined) {
  if (!value) return "Date unavailable"
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(date)
}

export function NewsFindingCard({ finding }: { finding: NewsFindingPublic }) {
  return (
    <Card className="transition-colors hover:border-primary/30">
      <CardHeader className="gap-3 px-5 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline">{finding.source_name}</Badge>
          <span className="text-muted-foreground inline-flex items-center gap-1 text-xs">
            <CalendarDays className="size-3.5" />
            {formatDate(finding.published_at)}
          </span>
          <Badge variant="secondary" className="ml-auto">
            Match {finding.relevance_score}%
          </Badge>
        </div>
        <h3 className="text-base leading-snug font-semibold">
          {finding.title}
        </h3>
      </CardHeader>
      <CardContent className="px-5">
        <p className="text-muted-foreground text-sm leading-relaxed">
          {finding.summary}
        </p>
        <a
          href={finding.url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          Read original story
          <ExternalLink className="size-3.5" />
          <ArrowUpRight className="sr-only" />
        </a>
      </CardContent>
    </Card>
  )
}
