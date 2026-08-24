import type { ButtonHTMLAttributes } from "react";

/** A quiet square button for row actions and overlay chrome. */
export default function IconButton({
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      {...props}
      className={`grid size-6 place-items-center rounded-sm text-muted transition-colors hover:bg-raised hover:text-mint focus-visible:ring-1 focus-visible:ring-signal focus-visible:outline-none ${className}`}
    />
  );
}
