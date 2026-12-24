import { zodResolver } from "@hookform/resolvers/zod"
import { Plus } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"
import type { WatchlistCreate } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { LoadingButton } from "@/components/ui/loading-button"

const schema = z.object({
  name: z.string().trim().min(1, "Give this watchlist a name").max(100),
  query: z.string().trim().min(1, "Enter a company, sector, or topic").max(500),
  description: z.string().max(1000),
})

type FormValues = z.infer<typeof schema>

type CreateWatchlistDialogProps = {
  isPending: boolean
  onCreate: (input: WatchlistCreate) => Promise<void>
}

export function CreateWatchlistDialog({
  isPending,
  onCreate,
}: CreateWatchlistDialogProps) {
  const [open, setOpen] = useState(false)
  const [submitError, setSubmitError] = useState("")
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", query: "", description: "" },
  })

  async function submit(values: FormValues) {
    setSubmitError("")
    try {
      await onCreate({
        name: values.name.trim(),
        query: values.query.trim(),
        description: values.description.trim() || null,
        is_active: true,
      })
      form.reset()
      setOpen(false)
    } catch (error) {
      setSubmitError(
        error instanceof Error ? error.message : "Could not create watchlist",
      )
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!isPending) setOpen(nextOpen)
      }}
    >
      <DialogTrigger asChild>
        <Button size="sm">
          <Plus />
          New watchlist
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Create a news watchlist</DialogTitle>
          <DialogDescription>
            Choose a topic and the search query used to discover relevant news.
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form onSubmit={form.handleSubmit(submit)} className="space-y-4">
            {submitError && (
              <p role="alert" className="text-sm text-destructive">
                {submitError}
              </p>
            )}
            <FormField
              control={form.control}
              name="name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Name</FormLabel>
                  <FormControl>
                    <Input placeholder="Semiconductors" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="query"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Research query</FormLabel>
                  <FormControl>
                    <Input
                      placeholder="TSMC semiconductor supply chain"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="description"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Description (optional)</FormLabel>
                  <FormControl>
                    <textarea
                      className="border-input bg-background placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-ring/50 min-h-20 w-full rounded-md border px-3 py-2 text-sm outline-none focus-visible:ring-[3px]"
                      placeholder="What are you hoping to follow?"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <DialogFooter>
              <LoadingButton type="submit" loading={isPending}>
                Create watchlist
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
