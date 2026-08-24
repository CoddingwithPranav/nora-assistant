import type { ReactNode } from "react";

type Props = {
  children: ReactNode;
  className?: string;
};

/** Uppercase mono lettering. Every readout and label in the console uses it. */
export default function HudLabel({ children, className = "" }: Props) {
  return (
    <span className={`hud-type text-[10px] leading-none ${className}`}>
      {children}
    </span>
  );
}
