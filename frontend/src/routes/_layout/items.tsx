import { createFileRoute } from "@tanstack/react-router"

import { ItemsWorkspace } from "@/features/items/components/ItemsWorkspace"

export const Route = createFileRoute("/_layout/items")({
  component: ItemsWorkspace,
  head: () => ({
    meta: [
      {
        title: "Items - Stock Market Tracking",
      },
    ],
  }),
})
