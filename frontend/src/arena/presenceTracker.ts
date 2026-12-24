import { watch } from "vue";
import { useNetplayLobbyStore } from "@/arena/netplayLobbyStore";
import api from "@/services/api";
import storeAuth from "@/stores/auth";

const HEARTBEAT_MS = 25_000;

let started = false;
let timer: number | null = null;
let lastSignature = "";

// One id per page load. sessionStorage would be copied into a duplicated tab,
// and two tabs sharing an id overwrite each other's state. A reload doesn't
// leave a ghost: the old page's offline beacon clears its entry.
const TAB_ID =
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;

function getTabId(): string {
  return TAB_ID;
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

  // A browser Guest sends no game activity, so presence says what it plays.
  const room = useNetplayLobbyStore().activeSession?.room;
  const audio = detectListeningTrack();
  const payload = room
    ? {
        tab_id: getTabId(),
        online: true,
        state: "playing" as const,
        rom_id: room.game_id || undefined,
        rom_name: room.rom_name || room.room_name,
        platform_slug: room.platform_slug || undefined,
        platform_name: room.platform_name || undefined,
      }
    : {
        tab_id: getTabId(),
        online: true,
        state: audio.playing ? ("listening" as const) : ("browsing" as const),
        track_title: audio.playing ? audio.title : undefined,
      };

  const sig = `${payload.state}:${room?.session_id ?? ""}:${
    "track_title" in payload ? (payload.track_title ?? "") : ""
  }`;
  // A hidden tab that is only browsing may fall silent, but a game in a
  // background tab is still being played.
  if (
    !force &&
    !room &&
    sig === lastSignature &&
    document.visibilityState === "hidden"
  ) {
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

  // Joining or leaving a Netplay room shows in the Lobby right away.
  watch(
    () => useNetplayLobbyStore().activeSession?.room.session_id ?? null,
    () => void sendHeartbeat(true),
  );

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      void sendHeartbeat(true);
    }
  });
  window.addEventListener("pagehide", sendOfflineBeacon);
}
