type Tone = "ok" | "fault" | "idle";

const TONE: Record<Tone, string> = {
  ok: "bg-signal shadow-[0_0_6px_var(--color-signal)]",
  fault: "bg-fault",
  idle: "bg-line-strong",
};

export default function StatusDot({ tone }: { tone: Tone }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block size-[5px] shrink-0 rounded-full ${TONE[tone]}`}
    />
  );
}
