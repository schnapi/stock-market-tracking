import { expect, type Page, test } from "@playwright/test"

import type {
  NewsFinding,
  ResearchJob,
  Watchlist,
  WatchlistInput,
} from "../src/features/news/api"

const watchlistId = "6a33dbd4-ea6f-4e49-9e7e-734a804597a1"
const jobId = "21ec9f3b-81bc-47db-af3e-01b9c15a9aaa"

const initialWatchlist: Watchlist = {
  id: watchlistId,
  owner_id: "b5e5e3a8-6bd0-4840-9ed1-a9236cb50ea5",
  name: "Semiconductors",
  query: "TSMC semiconductor supply chain",
  description: null,
  is_active: true,
  created_at: "2026-01-01T10:00:00Z",
  updated_at: "2026-01-01T10:00:00Z",
}

const completedJob: ResearchJob = {
  id: jobId,
  watchlist_id: watchlistId,
  status: "completed",
  progress: 100,
  result_count: 1,
  error: null,
  created_at: "2026-01-02T10:00:00Z",
  updated_at: "2026-01-02T10:01:00Z",
}

const runningJob: ResearchJob = {
  ...completedJob,
  status: "running",
  progress: 25,
  result_count: 0,
}

const finding: NewsFinding = {
  id: "5b634425-a1d2-48bc-82e7-a678250ab90b",
  job_id: jobId,
  title: "Chipmaker announces new manufacturing investment",
  url: "https://example.com/semiconductors",
  source_name: "Example News",
  published_at: "2026-01-02T09:00:00Z",
  summary: "A new investment expands semiconductor production capacity.",
  relevance_score: 92,
  created_at: "2026-01-02T10:01:00Z",
}

async function mockNewsApi(
  page: Page,
  options: { watchlists?: Watchlist[]; includeResearch?: boolean } = {},
) {
  let watchlists = options.watchlists ?? []
  let jobs: ResearchJob[] = []

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request()
    const { pathname } = new URL(request.url())
    const method = request.method()

    if (pathname === "/api/v1/users/me" && method === "GET") {
      await route.fulfill({
        json: {
          id: "b5e5e3a8-6bd0-4840-9ed1-a9236cb50ea5",
          email: "news-test@example.com",
          full_name: "News Test",
          is_active: true,
          is_superuser: true,
        },
      })
      return
    }

    if (pathname === "/api/v1/watchlists/" && method === "GET") {
      await route.fulfill({
        json: { data: watchlists, count: watchlists.length },
      })
      return
    }

    if (pathname === "/api/v1/watchlists/" && method === "POST") {
      const input = request.postDataJSON() as WatchlistInput
      const created: Watchlist = {
        ...input,
        id: watchlistId,
        owner_id: "b5e5e3a8-6bd0-4840-9ed1-a9236cb50ea5",
        created_at: "2026-01-01T10:00:00Z",
        updated_at: "2026-01-01T10:00:00Z",
      }
      watchlists = [created, ...watchlists]
      await route.fulfill({ status: 201, json: created })
      return
    }

    if (pathname === "/api/v1/research/jobs" && method === "GET") {
      await route.fulfill({ json: { data: jobs, count: jobs.length } })
      return
    }

    if (
      pathname === `/api/v1/research/watchlists/${watchlistId}/jobs` &&
      method === "POST"
    ) {
      jobs = [runningJob]
      await route.fulfill({ status: 202, json: runningJob })
      return
    }

    if (
      pathname === `/api/v1/research/jobs/${jobId}/events` &&
      options.includeResearch
    ) {
      await route.fulfill({
        status: 200,
        contentType: "text/event-stream",
        body: `event: job\ndata: ${JSON.stringify(completedJob)}\n\n`,
      })
      return
    }

    if (
      pathname === `/api/v1/research/jobs/${jobId}/findings` &&
      method === "GET"
    ) {
      const data = options.includeResearch ? [finding] : []
      await route.fulfill({ json: { data, count: data.length } })
      return
    }

    await route.fulfill({ status: 404, json: { detail: "Not mocked" } })
  })
}

test.describe("News workspace", () => {
  test("creates and selects a watchlist", async ({ page }) => {
    await mockNewsApi(page)
    await page.goto("/news")

    await expect(
      page.getByRole("heading", { name: "News radar" }),
    ).toBeVisible()
    await expect(page.getByText("Start with a topic")).toBeVisible()

    await page.getByRole("button", { name: "New watchlist" }).click()
    await page.getByLabel("Name").fill("Semiconductors")
    await page
      .getByLabel("Research query")
      .fill("TSMC semiconductor supply chain")
    await page.getByRole("button", { name: "Create watchlist" }).click()

    await expect(page.getByText("Watchlist created")).toBeVisible()
    await expect(
      page.getByRole("heading", { name: "Semiconductors", exact: true }),
    ).toBeVisible()
    await expect(
      page.getByText("Searching for “TSMC semiconductor supply chain”"),
    ).toBeVisible()
  })

  test("streams research completion and renders findings", async ({ page }) => {
    await mockNewsApi(page, {
      watchlists: [initialWatchlist],
      includeResearch: true,
    })
    await page.goto("/news")

    await page.getByRole("button", { name: "Research now" }).click()

    await expect(page.getByText("Collected 1 story.")).toBeVisible()
    await expect(
      page.getByText("Chipmaker announces new manufacturing investment"),
    ).toBeVisible()
    await expect(
      page.getByRole("link", { name: "Read original story" }),
    ).toHaveAttribute("href", finding.url)
  })
})
