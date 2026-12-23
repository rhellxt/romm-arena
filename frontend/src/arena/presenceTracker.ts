import { watch } from "vue";
import api from "@/services/api";
import storeAuth from "@/stores/auth";

const HEARTBEAT_MS = 25_000;
const TAB_ID_KEY = "arena_tab_id";

let started = false;
let timer: number | null = null;
let lastSignature = "";

function getTabId(): string {
  try {
    let id = sessionStorage.getItem(TAB_ID_KEY);
    if (!id) {
      id =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
      sessionStorage.setItem(TAB_ID_KEY, id);
    }
    return id;
  } catch {
    return "tab-default";
  }
}

function readCsrfCookie(): string {
  const match = document.cookie.match(/(?:^|;\s*)romm_csrftoken=([^;]+)/);
  return match?.[1] ? decodeURIComponent(match[1]) : "";
}

function detectListeningTrack(): { playing: boolean; title: string } {
  const audios = document.querySelectorAll<HTMLAudioElement>("audio");
  let anyPlaying = false;
  for (const audio of audios) {
    // Netplay voice chat plays a live stream, not a soundtrack file.
    if (audio.srcObject) continue;
    if (!audio.paused && !audio.ended && audio.readyState >= 2) {
      anyPlaying = true;
      break;
    }
  }
  if (!anyPlaying) return { playing: false, title: "" };

  const meta = navigator.mediaSession?.metadata;
  const parts = [meta?.title, meta?.album].filter(Boolean);
  return { playing: true, title: parts.join(" - ") };
}

async function sendHeartbeat(force = false): Promise<void> {
  const authStore = storeAuth();
  if (!authStore.user?.id) return;

  const audio = detectListeningTrack();
  const payload = {
    tab_id: getTabId(),
    online: true,
    state: audio.playing ? ("listening" as const) : ("browsing" as const),
    track_title: audio.playing ? audio.title : undefined,
  };

  const sig = `${payload.state}:${payload.track_title ?? ""}`;
  if (!force && sig === lastSignature && document.visibilityState === "hidden") {
    return;
  }
  lastSignature = sig;

  try {
    await api.post("/arena/presence", payload);
  } catch {
    // Ignore transient network errors on background presence heartbeats.
  }
}

function sendOfflineBeacon(): void {
  const authStore = storeAuth();
  if (!authStore.user?.id) return;

  const csrf = readCsrfCookie();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (csrf) {
    headers["x-csrftoken"] = csrf;
  }

  try {
    void fetch("/api/arena/presence", {
      method: "POST",
      keepalive: true,
      credentials: "include",
      headers,
      body: JSON.stringify({
        tab_id: getTabId(),
        online: false,
      }),
    });
  } catch {
    // Best-effort cleanup on unload.
  }
}

export function startPresenceTracker(): void {
  if (started || typeof window === "undefined") return;
  started = true;

  const authStore = storeAuth();

  watch(
    () => authStore.user?.id ?? null,
    (userId) => {
      if (timer !== null) {
        window.clearInterval(timer);
        timer = null;
      }
      if (userId) {
        void sendHeartbeat(true);
        timer = window.setInterval(() => {
          void sendHeartbeat(false);
        }, HEARTBEAT_MS);
      }
    },
    { immediate: true },
  );

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      void sendHeartbeat(true);
    }
  });
  window.addEventListener("pagehide", sendOfflineBeacon);
}
