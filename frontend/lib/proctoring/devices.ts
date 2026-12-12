/**
 * One camera or microphone held open for the session recording. Nothing is
 * judged from what it captures (P-32): this only notices that the device
 * stopped, tries to reopen it, and says when it is back.
 */
import { DEVICE_RETRY_MS, type Device, type LossKind } from "./device-watch";

const CONSTRAINTS: Record<Device, MediaStreamConstraints> = {
  camera: { video: { facingMode: "user" }, audio: false },
  microphone: { audio: true, video: false },
};

export function openDevice(device: Device, navigator: Navigator = window.navigator): Promise<MediaStream> {
  return navigator.mediaDevices.getUserMedia(CONSTRAINTS[device]);
}

export function isPermissionDenied(error: unknown): boolean {
  return error instanceof DOMException && (error.name === "NotAllowedError" || error.name === "SecurityError");
}

export interface DeviceMonitorOptions {
  device: Device;
  onLost: (kind: LossKind) => void;
  onRecovered: (stream: MediaStream) => void;
  navigator?: Navigator;
}

export class DeviceMonitor {
  private stream: MediaStream | null = null;
  private stopped = false;
  private lostKind: LossKind | null = null;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;
  private reacquiring: Promise<boolean> | null = null;
  private permission: PermissionStatus | null = null;
  private readonly nav: Navigator;

  constructor(private readonly options: DeviceMonitorOptions) {
    this.nav = options.navigator ?? window.navigator;
  }

  start(stream: MediaStream): void {
    this.attach(stream);
    this.watchPermission();
  }

  live(): boolean {
    return this.stream?.getTracks()[0]?.readyState === "live";
  }

  currentStream(): MediaStream | null {
    return this.lostKind === null ? this.stream : null;
  }

  /** Reopen a lost device now. True when it is live. */
  reacquire(): Promise<boolean> {
    if (this.stopped) return Promise.resolve(false);
    if (this.lostKind === null) return Promise.resolve(true);
    this.reacquiring ??= this.recover().finally(() => {
      this.reacquiring = null;
    });
    return this.reacquiring;
  }

  stop(): void {
    this.stopped = true;
    this.clearRetry();
    if (this.permission) this.permission.onchange = null;
    this.release();
  }

  private attach(stream: MediaStream): void {
    this.stream = stream;
    const track = stream.getTracks()[0];
    if (track) {
      track.onended = () => this.lose(this.permission?.state === "denied" ? "permission" : "stream");
    }
  }

  private release(): void {
    this.stream?.getTracks().forEach((track) => {
      track.onended = null;
      track.stop();
    });
    this.stream = null;
  }

  private watchPermission(): void {
    if (!this.nav.permissions) return;
    this.nav.permissions
      .query({ name: this.options.device as PermissionName })
      .then((status) => {
        this.permission = status;
        status.onchange = () => {
          if (status.state !== "granted") this.lose("permission");
          else if (this.lostKind === "permission") void this.reacquire();
        };
      })
      // A browser that cannot be asked about this permission still reports the
      // loss through the track ending.
      .catch(() => undefined);
  }

  private lose(kind: LossKind): void {
    if (this.stopped || this.lostKind === kind || this.lostKind === "permission") return;
    if (this.lostKind === null) this.release();
    this.lostKind = kind;
    this.options.onLost(kind);
    if (kind === "stream") this.scheduleRetry();
    else this.clearRetry();
  }

  private scheduleRetry(): void {
    this.clearRetry();
    if (this.stopped || this.lostKind !== "stream") return;
    this.retryTimer = setTimeout(() => {
      this.retryTimer = null;
      void this.reacquire().then((live) => {
        if (!live) this.scheduleRetry();
      });
    }, DEVICE_RETRY_MS);
  }

  private clearRetry(): void {
    if (this.retryTimer !== null) clearTimeout(this.retryTimer);
    this.retryTimer = null;
  }

  private async recover(): Promise<boolean> {
    let stream: MediaStream;
    try {
      stream = await openDevice(this.options.device, this.nav);
    } catch (error) {
      if (isPermissionDenied(error)) this.lose("permission");
      return false;
    }
    if (this.stopped) {
      stream.getTracks().forEach((track) => track.stop());
      return false;
    }
    this.attach(stream);
    this.lostKind = null;
    this.clearRetry();
    this.options.onRecovered(stream);
    return true;
  }
}
