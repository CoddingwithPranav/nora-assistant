"use client";

import { useCallback, useEffect, useState } from "react";

export type MicDevices = {
  devices: MediaDeviceInfo[];
  deviceId: string;
  setDeviceId: (id: string) => void;
  /** Re-enumerates; labels only appear once mic permission has been granted. */
  refresh: () => Promise<void>;
};

export function useMicDevices(): MicDevices {
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [deviceId, setDeviceId] = useState("");

  const refresh = useCallback(async () => {
    try {
      const all = await navigator.mediaDevices.enumerateDevices();
      setDevices(all.filter((device) => device.kind === "audioinput"));
    } catch {
      // Not fatal -- the browser default still works.
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { devices, deviceId, setDeviceId, refresh };
}
