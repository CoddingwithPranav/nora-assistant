import type { ReactNode } from "react";

/** Sidebar rail plus the main console column. */
export default function AppShell({
  sidebar,
  children,
}: {
  sidebar: ReactNode;
  children: ReactNode;
}) {
  return (
    <main className="hud-grid flex h-screen overflow-hidden">
      {sidebar}
      <section className="flex min-h-0 min-w-0 flex-1 flex-col">{children}</section>
    </main>
  );
}
