/**
 * Four corner ticks framing a region. Purely decorative -- it is the cheapest
 * way to make a plain rectangle read as an instrument panel.
 */
export default function CornerBrackets({ className = "" }: { className?: string }) {
  const corner =
    "pointer-events-none absolute size-3 border-line-strong opacity-70";
  return (
    <div aria-hidden="true" className={`absolute inset-0 ${className}`}>
      <span className={`${corner} top-0 left-0 border-t border-l`} />
      <span className={`${corner} top-0 right-0 border-t border-r`} />
      <span className={`${corner} bottom-0 left-0 border-b border-l`} />
      <span className={`${corner} right-0 bottom-0 border-r border-b`} />
    </div>
  );
}
