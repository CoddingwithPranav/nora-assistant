"use client";

import HudLabel from "@/components/ui/HudLabel";
import type { MicDevices } from "@/hooks/useMicDevices";

/** Mic picker. Locked while a call is up -- the track cannot be swapped live. */
export default function DeviceSelect({
  devices,
  disabled,
}: {
  devices: MicDevices;
  disabled: boolean;
}) {
  return (
    <label className="flex items-center gap-2">
      <HudLabel className="text-faint">Input</HudLabel>
      <select
        value={devices.deviceId}
        disabled={disabled}
        onChange={(event) => devices.setDeviceId(event.target.value)}
        className="hud-type max-w-[168px] truncate border border-line bg-surface px-2 py-1.5 text-[10px] text-muted transition-colors hover:border-line-strong focus-visible:ring-1 focus-visible:ring-signal focus-visible:outline-none disabled:opacity-40"
      >
        <option value="">Default</option>
        {devices.devices.map((device, index) => (
          <option key={device.deviceId} value={device.deviceId}>
            {device.label || `Microphone ${index + 1}`}
          </option>
        ))}
      </select>
    </label>
  );
}
