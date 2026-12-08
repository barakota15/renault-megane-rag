import * as React from "react"
import { Slot } from "@radix-ui/react-slot"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

const buttonVariants = cva(
  "pressable inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium focus-visible:outline-none disabled:pointer-events-none disabled:opacity-45 cursor-pointer select-none",
  {
    variants: {
      variant: {
        default: "bg-[#F59E0B] text-[#0A0A0B] font-semibold hover:bg-[#D97706]",
        secondary: "bg-[#161618] text-[#F4F4F5] border border-white/[0.08] hover:bg-[#1C1C1F] hover:border-white/[0.14]",
        ghost: "text-[#A1A1AA] hover:text-[#F4F4F5] hover:bg-white/[0.05]",
        outline: "border border-white/[0.1] bg-transparent text-[#E4E4E7] hover:bg-white/[0.04] hover:border-white/[0.16]",
        destructive: "bg-red-500/15 text-red-400 border border-red-500/25 hover:bg-red-500/25",
      },
      size: {
        default: "h-9 px-3.5 py-2",
        sm: "h-8 rounded-md px-2.5 text-xs",
        icon: "h-8 w-8",
        "icon-sm": "h-7 w-7 rounded-md",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button"
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    )
  }
)
Button.displayName = "Button"
