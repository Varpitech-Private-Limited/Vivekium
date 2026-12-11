import { describe, expect, it, vi } from "vitest";

import { DeviceMonitor } from "./devices";

function stream() {
  const track = { readyState: "live", onended: null as null | (() => void), stop: vi.fn() };
  return { track, media: { getTracks: () => [track] } as unknown as MediaStream };
}

describe("DeviceMonitor", () => {
  it("reports an ended track as a loss and reopens the device", async () => {
    const first = stream();
    const second = stream();
    const getUserMedia = vi.fn(async () => second.media);
    const onLost = vi.fn();
    const onRecovered = vi.fn();
    const monitor = new DeviceMonitor({
      device: "camera",
      onLost,
      onRecovered,
      navigator: { mediaDevices: { getUserMedia } } as unknown as Navigator,
    });
    monitor.start(first.media);
    first.track.onended?.();
    expect(onLost).toHaveBeenCalledWith("stream");
    expect(monitor.currentStream()).toBeNull();
    expect(await monitor.reacquire()).toBe(true);
    expect(onRecovered).toHaveBeenCalledWith(second.media);
    monitor.stop();
    expect(second.track.stop).toHaveBeenCalled();
  });
});
