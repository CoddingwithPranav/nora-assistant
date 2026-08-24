import HudLabel from "@/components/ui/HudLabel";

export default function EmptyState() {
  return (
    <div className="m-auto max-w-sm text-center">
      <HudLabel className="text-signal">Standing by</HudLabel>
      <p className="mt-3 text-sm leading-relaxed text-muted">
        Start voice and just speak — Nora detects when you stop, and you can
        interrupt her mid-answer. Or type below.
      </p>
    </div>
  );
}
