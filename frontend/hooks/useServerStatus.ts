"use client";

import { useEffect, useState } from "react";

import { fetchStatus } from "@/lib/api";
import type { ServerStatus } from "@/lib/types";

const POLL_MS = 10_000;

/** Polls the backend health endpoint so the status rail stays honest. */
export function useServerStatus(): ServerStatus {
  const [status, setStatus] = useState<ServerStatus>({
    online: false,
    llmReady: false,
  });

  useEffect(() => {
    let cancelled = false;

    const check = async () => {
      try {
        const next = await fetchStatus();
        if (!cancelled) setStatus(next);
      } catch {
        if (!cancelled) setStatus({ online: false, llmReady: false });
      }
    };

    check();
    const timer = setInterval(check, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  return status;
}
