// What the UI needs from the desktop shell, with a browser fallback so the
// same pages run in a normal browser (development, screenshots).
import { invoke, isTauri } from "@tauri-apps/api/core";

export const inApp = isTauri();
const params = new URLSearchParams(location.search);

/** Port of the local tracking server. */
export async function serverPort(): Promise<number> {
  if (inApp) {
    // The shell starts the server and learns its port; wait for it.
    for (;;) {
      const port = await invoke<number | null>("server_port");
      if (port) return port;
      await new Promise((r) => setTimeout(r, 250));
    }
  }
  return Number(params.get("port") || location.port || 39540);
}

export async function restartServer(): Promise<void> {
  if (inApp) await invoke("restart_server");
}

export async function openSettings(tab?: string): Promise<void> {
  if (inApp) await invoke("open_settings", { tab: tab ?? null });
  else window.open(`settings.html${location.search}${tab ? `#${tab}` : ""}`, "_blank", "width=760,height=600");
}

export async function quitApp(): Promise<void> {
  if (inApp) await invoke("quit");
}

export async function copyText(text: string): Promise<void> {
  if (inApp) {
    const { writeText } = await import("@tauri-apps/plugin-clipboard-manager");
    await writeText(text);
  } else {
    await navigator.clipboard.writeText(text);
  }
}

export async function openUrl(url: string): Promise<void> {
  if (inApp) {
    const { openUrl: open } = await import("@tauri-apps/plugin-opener");
    await open(url);
  } else {
    window.open(url, "_blank", "noopener");
  }
}

/** Absolute path of a file the user picks, or null. Needs the desktop app. */
export async function pickFile(kind: "vrm" | "png"): Promise<string | null> {
  if (!inApp) throw new Error("Choosing files needs the desktop app.");
  const { open } = await import("@tauri-apps/plugin-dialog");
  const filters =
    kind === "vrm"
      ? [{ name: "VRM avatar", extensions: ["vrm"] }]
      : [{ name: "PNG image", extensions: ["png"] }];
  const res = await open({ multiple: false, directory: false, filters });
  return typeof res === "string" ? res : null;
}

export type Platform = "macos" | "windows" | "linux";
export function platform(): Platform {
  const ua = navigator.userAgent;
  if (/Mac/i.test(ua)) return "macos";
  if (/Win/i.test(ua)) return "windows";
  return "linux";
}

/** System camera-privacy settings, where the OS has a link for them. */
export function cameraSettingsUrl(): string | null {
  switch (platform()) {
    case "macos":
      return "x-apple.systempreferences:com.apple.preference.security?Privacy_Camera";
    case "windows":
      return "ms-settings:privacy-webcam";
    default:
      return null;
  }
}
