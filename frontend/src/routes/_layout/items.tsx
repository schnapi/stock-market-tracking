import { createFileRoute, redirect } from "@tanstack/react-router"

// import { ItemsWorkspace } from "@/features/items/components/ItemsWorkspace"

export const Route = createFileRoute("/_layout/items")({
  beforeLoad: () => {
    throw redirect({ to: "/" })
  },
  // component: ItemsWorkspace,
  head: () => ({
    meta: [
      {
        title: "Items - Stock Market Tracking",
      },
    ],
  }),
})
