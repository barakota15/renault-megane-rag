import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors",
  {
    variants: {
      variant: {
        default: "border-white/[0.08] bg-[#161618] text-[#D4D4D8]",
        amber: "border-amber-500/30 bg-amber-500/12 text-amber-300",
        emerald: "border-emerald-500/30 bg-emerald-500/12 text-emerald-300",
        sky: "border-sky-500/30 bg-sky-500/12 text-sky-300",
        muted: "border-white/[0.06] bg-white/[0.03] text-[#A1A1AA]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />
}
