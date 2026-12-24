import { Link } from "@tanstack/react-router"

import { cn } from "@/lib/utils"

interface LogoProps {
  variant?: "full" | "icon" | "responsive"
  className?: string
  asLink?: boolean
}

export function Logo({
  variant = "full",
  className,
  asLink = true,
}: LogoProps) {
  const content =
    variant === "responsive" ? (
      <>
        <span
          className={cn(
            "font-semibold tracking-tight group-data-[collapsible=icon]:hidden",
            className,
          )}
        >
          Stock Market Tracking
        </span>
        <span
          className={cn(
            "size-7 hidden rounded-md border items-center justify-center font-bold group-data-[collapsible=icon]:flex",
            className,
          )}
        >
          SM
        </span>
      </>
    ) : (
      <span
        className={cn(
          variant === "full"
            ? "font-semibold tracking-tight"
            : "size-7 rounded-md border flex items-center justify-center font-bold",
          className,
        )}
      >
        {variant === "full" ? "Stock Market Tracking" : "SM"}
      </span>
    )

  if (!asLink) {
    return content
  }

  return (
    <Link to="/" aria-label="Stock Market Tracking">
      {content}
    </Link>
  )
}
