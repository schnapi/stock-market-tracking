import { createFileRoute } from "@tanstack/react-router"

import { NewsWorkspace } from "@/features/news/components/NewsWorkspace"

export const Route = createFileRoute("/_layout/news")({
  component: NewsPage,
  head: () => ({
    meta: [{ title: "News Radar - FastAPI Template" }],
  }),
})

function NewsPage() {
  return <NewsWorkspace />
}
