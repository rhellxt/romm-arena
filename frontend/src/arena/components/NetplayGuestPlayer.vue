<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import {
  type ActiveNetplaySession,
  useNetplayLobbyStore,
} from "@/arena/netplayLobbyStore";
import storeAuth from "@/stores/auth";

const { t } = useI18n();
const lobby = useNetplayLobbyStore();
const authStore = storeAuth();

interface CtrlButtonDef {
  idx: number;
  label: string;
}

interface RosterMember {
  socketId?: string;
  player_name?: string;
  userid?: string;
}

type NoiseGateLevel = "low" | "medium" | "high";

const NOISE_GATE_THRESHOLDS: Record<NoiseGateLevel, number> = {
  low: 0.008,
  medium: 0.02,
  high: 0.045,
};
const NOISE_GATE_HANGOVER_MS = 350;
const VOICE_SPEAKER_FADEOUT_MS = 450;

const CTRL_BUTTONS: CtrlButtonDef[] = [
  { idx: 4, label: "D-Pad Up" },
  { idx: 5, label: "D-Pad Down" },
  { idx: 6, label: "D-Pad Left" },
  { idx: 7, label: "D-Pad Right" },
  { idx: 0, label: "B (South)" },
  { idx: 8, label: "A (East)" },
  { idx: 1, label: "Y (West)" },
  { idx: 9, label: "X (North)" },
  { idx: 10, label: "L1 / L" },
  { idx: 11, label: "R1 / R" },
  { idx: 12, label: "L2" },
  { idx: 13, label: "R2" },
  { idx: 14, label: "L3" },
  { idx: 15, label: "R3" },
  { idx: 2, label: "Select" },
  { idx: 3, label: "Start" },
];

const DEFAULT_KEY_BINDS: Record<number, string> = {
  0: "KeyZ",
  1: "KeyA",
  2: "Backspace",
  3: "Enter",
  4: "ArrowUp",
  5: "ArrowDown",
  6: "ArrowLeft",
  7: "ArrowRight",
  8: "KeyX",
  9: "KeyS",
  10: "KeyQ",
  11: "KeyW",
  12: "KeyD",
  13: "KeyF",
  14: "",
  15: "",
};

const DEFAULT_GP_BINDS: Record<number, number> = {
  0: 0,
  8: 1,
  1: 2,
  9: 3,
  10: 4,
  11: 5,
  12: 6,
  13: 7,
  2: 8,
  3: 9,
  14: 10,
  15: 11,
  4: 12,
  5: 13,
  6: 14,
  7: 15,
};

const KEY_STORAGE = "arena_netplay_keymap_v1";
const GP_STORAGE = "arena_netplay_gpmap_v1";

function loadMap<T extends Record<number, unknown>>(
  key: string,
  fallback: T,
): T {
  try {
    const raw = JSON.parse(localStorage.getItem(key) || "null");
    if (raw && typeof raw === "object") return { ...fallback, ...raw };
  } catch {
    // Ignore corrupt localStorage entries.
  }
  return { ...fallback };
}

const keyBinds = ref<Record<number, string>>(
  loadMap(KEY_STORAGE, DEFAULT_KEY_BINDS),
);
const gpBinds = ref<Record<number, number>>(
  loadMap(GP_STORAGE, DEFAULT_GP_BINDS),
);

const stageRef = ref<HTMLElement | null>(null);
const videoRef = ref<HTMLVideoElement | null>(null);
const voiceAudioRef = ref<HTMLAudioElement | null>(null);

const statusText = ref("");
const waitMessage = ref("");
const showWaitOverlay = ref(true);
const hostEnded = ref(false);
const volume = ref(0.2);
const muted = ref(false);

const showStats = ref(false);
const statsLines = ref<string[]>([]);

const showChat = ref(false);
const chatInput = ref("");
const chatMessages = ref<{ id: number; name: string; text: string }[]>([]);
const chatToasts = ref<{ id: number; name: string; text: string }[]>([]);
let nextChatId = 1;

// Voice chat (WebRTC 2nd Opus audio transceiver, netplay.23 compatible)
const micEnabled = ref(false);
const showVoicePanel = ref(false);
const micDevices = ref<MediaDeviceInfo[]>([]);
const selectedMicId = ref("");
const micGain = ref(1.0); // 0.2 .. 1.5
const noiseGate = ref<NoiseGateLevel>("medium");
const voiceError = ref("");
const activeSpeakers = ref<{ slot: number; label: string }[]>([]);

const showControls = ref(false);
const controlsTab = ref<"key" | "gp">("key");
const listening = ref<{ mode: "key" | "gp"; idx: number } | null>(null);

const showTouch = ref(false);

const activeSession = computed(() => lobby.activeSession);

let ws: WebSocket | null = null;
let pc: RTCPeerConnection | null = null;
let inputDc: RTCDataChannel | null = null;
let voiceTransceiver: RTCRtpTransceiver | null = null;
let mediaStream: MediaStream | null = null;
let voiceStream: MediaStream | null = null;
let closed = false;
let everConnected = false;
let playerIndex = 1;
let hostSid: string | null = null;
let hostEncoder = "";
let myUserid = "";
let currentRoster: Record<string, RosterMember> = {};
let remoteDescSet = false;
let pendingCands: RTCIceCandidateInit[] = [];
let ackSeq = 1;
const pendingAcks = new Map<number, (val: unknown) => void>();

// Voice microphone Web Audio pipeline
const speakerTimers = new Map<number, number>();
let micRawStream: MediaStream | null = null;
let micAudioCtx: AudioContext | null = null;
let micGainNode: GainNode | null = null;
let micAnalyser: AnalyserNode | null = null;
let micProcessedTrack: MediaStreamTrack | null = null;
let micGateTimer: number | null = null;
let lastMicAboveGate = 0;

let gpTimer: number | null = null;
let statsTimer: number | null = null;
let prevBytesReceived = 0;
let prevStatsTs = 0;
let origGetGamepads: (() => (Gamepad | null)[]) | null = null;
const lastBtnState: Record<number, number> = {};
const lastAxisState: Record<number, number> = {};
// Inputs the host currently sees as pressed.
const heldInputs = new Set<number>();

const codeToEjs = computed(() => {
  const map: Record<string, number> = {};
  for (const [ejsIdx, code] of Object.entries(keyBinds.value)) {
    if (code) map[code] = Number(ejsIdx);
  }
  return map;
});

function saveMappings() {
  try {
    localStorage.setItem(KEY_STORAGE, JSON.stringify(keyBinds.value));
    localStorage.setItem(GP_STORAGE, JSON.stringify(gpBinds.value));
  } catch {
    // Ignore storage quota errors.
  }
}

function resetMappings() {
  keyBinds.value = { ...DEFAULT_KEY_BINDS };
  gpBinds.value = { ...DEFAULT_GP_BINDS };
  listening.value = null;
  saveMappings();
}

function formatKey(code: string): string {
  if (!code) return "-";
  if (code.startsWith("Key")) return code.slice(3);
  if (code.startsWith("Digit")) return code.slice(5);
  return code;
}

function resolveSlotPrefix(fromUid?: string, fromName?: string): string {
  const keys = Object.keys(currentRoster || {});
  if (fromUid) {
    const idx = keys.indexOf(String(fromUid));
    if (idx >= 0) return `P${idx + 1} `;
  }
  if (fromName) {
    for (const [i, key] of keys.entries()) {
      const u = currentRoster[key];
      if (u && u.player_name === fromName) return `P${i + 1} `;
    }
  }
  return "";
}

function markSpeaker(slot: number, explicitName?: string) {
  const keys = Object.keys(currentRoster || {});
  const member = keys[slot] ? currentRoster[keys[slot]] : undefined;
  const name = explicitName || member?.player_name || `Player ${slot + 1}`;
  const label = `P${slot + 1} ${name}`;

  const existing = activeSpeakers.value.find((s) => s.slot === slot);
  if (!existing) {
    activeSpeakers.value = [...activeSpeakers.value, { slot, label }].sort(
      (a, b) => a.slot - b.slot,
    );
  } else if (existing.label !== label) {
    activeSpeakers.value = activeSpeakers.value.map((s) =>
      s.slot === slot ? { slot, label } : s,
    );
  }
  const prevTimer = speakerTimers.get(slot);
  if (prevTimer !== undefined) window.clearTimeout(prevTimer);
  speakerTimers.set(
    slot,
    window.setTimeout(() => {
      speakerTimers.delete(slot);
      activeSpeakers.value = activeSpeakers.value.filter(
        (s) => s.slot !== slot,
      );
    }, VOICE_SPEAKER_FADEOUT_MS),
  );
}

function stopMicrophone() {
  micEnabled.value = false;
  if (micGateTimer !== null) {
    window.clearInterval(micGateTimer);
    micGateTimer = null;
  }
  if (voiceTransceiver?.sender) {
    void voiceTransceiver.sender.replaceTrack(null).catch(() => {});
  }
  if (micProcessedTrack) {
    try {
      micProcessedTrack.stop();
    } catch {
      // Ignore stop error.
    }
    micProcessedTrack = null;
  }
  if (micRawStream) {
    micRawStream.getTracks().forEach((tr) => tr.stop());
    micRawStream = null;
  }
  if (micAudioCtx) {
    void micAudioCtx.close().catch(() => {});
    micAudioCtx = null;
  }
  micGainNode = null;
  micAnalyser = null;
}

async function refreshMicDevices() {
  if (!navigator.mediaDevices?.enumerateDevices) return;
  try {
    const list = await navigator.mediaDevices.enumerateDevices();
    micDevices.value = list.filter((d) => d.kind === "audioinput");
  } catch {
    // Ignore device enumeration errors.
  }
}

async function startMicrophone() {
  voiceError.value = "";
  if (!navigator.mediaDevices?.getUserMedia) {
    voiceError.value = t("arena.netplay.micUnsupported");
    showVoicePanel.value = true;
    micEnabled.value = false;
    return;
  }

  stopMicrophone();
  try {
    const audioConstraints: MediaTrackConstraints = {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    };
    if (selectedMicId.value) {
      audioConstraints.deviceId = { exact: selectedMicId.value };
    }
    micRawStream = await navigator.mediaDevices.getUserMedia({
      audio: audioConstraints,
      video: false,
    });
    void refreshMicDevices();

    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    micAudioCtx = new AudioCtx({ sampleRate: 48000 });
    if (micAudioCtx.state === "suspended") {
      await micAudioCtx.resume();
    }

    const src = micAudioCtx.createMediaStreamSource(micRawStream);
    micGainNode = micAudioCtx.createGain();
    micGainNode.gain.value = micGain.value;
    micAnalyser = micAudioCtx.createAnalyser();
    micAnalyser.fftSize = 1024;
    const dest = micAudioCtx.createMediaStreamDestination();

    src.connect(micGainNode);
    micGainNode.connect(micAnalyser);
    micAnalyser.connect(dest);

    micProcessedTrack = dest.stream.getAudioTracks()[0] ?? null;
    if (micProcessedTrack) {
      micProcessedTrack.enabled = false;
    }
    micEnabled.value = true;

    if (voiceTransceiver?.sender && micProcessedTrack) {
      await voiceTransceiver.sender.replaceTrack(micProcessedTrack);
    }

    const playerName = authStore.user?.username || "Guest";
    const timeBuf = new Float32Array(micAnalyser.fftSize);
    micGateTimer = window.setInterval(() => {
      if (!micEnabled.value || !micAnalyser || !micProcessedTrack) return;
      micAnalyser.getFloatTimeDomainData(timeBuf);
      let sum = 0;
      for (const sample of timeBuf) {
        sum += sample * sample;
      }
      const rms = Math.sqrt(sum / timeBuf.length);
      const thresh = NOISE_GATE_THRESHOLDS[noiseGate.value];
      const now = Date.now();
      let open = false;
      if (rms >= thresh) {
        lastMicAboveGate = now;
        open = true;
      } else if (now - lastMicAboveGate < NOISE_GATE_HANGOVER_MS) {
        open = true;
      }
      micProcessedTrack.enabled = open;
      if (open) markSpeaker(playerIndex, playerName);
    }, 30);
  } catch (err) {
    stopMicrophone();
    voiceError.value =
      err instanceof Error ? err.message : t("arena.netplay.micUnsupported");
    showVoicePanel.value = true;
  }
}

async function toggleMic() {
  if (micEnabled.value) {
    stopMicrophone();
  } else {
    await startMicrophone();
  }
}

watch(micGain, (val) => {
  if (micGainNode) micGainNode.gain.value = val;
});

watch(selectedMicId, async () => {
  if (micEnabled.value) {
    await startMicrophone();
  }
});

function markHostEnded(message?: string) {
  if (hostEnded.value || closed) return;
  hostEnded.value = true;
  stopMicrophone();
  // Leave the room right away: otherwise RomM makes this guest its host and
  // keeps listing it in the lobby.
  try {
    ws?.close();
    pc?.close();
  } catch {
    // Ignore close errors.
  }
  if (videoRef.value) {
    try {
      videoRef.value.pause();
      videoRef.value.srcObject = null;
    } catch {
      // Ignore video cleanup error.
    }
  }
  if (voiceAudioRef.value) {
    try {
      voiceAudioRef.value.pause();
      voiceAudioRef.value.srcObject = null;
    } catch {
      // Ignore voice audio cleanup error.
    }
  }
  statusText.value = t("arena.netplay.streamEnded");
  waitMessage.value = message || t("arena.netplay.roomClosed");
  showWaitOverlay.value = true;
}

function sendInput(index: number, value: number) {
  if (!inputDc || inputDc.readyState !== "open") return;
  if (value) heldInputs.add(index);
  else heldInputs.delete(index);
  try {
    inputDc.send(JSON.stringify({ player: playerIndex, index, value }));
  } catch {
    // Ignore transient DataChannel send errors.
  }
}

/**
 * Lets go of everything held. The browser sends no keyup once focus leaves the
 * game, so a held key would stay pressed on the host. A gamepad button that is
 * still down is sent again by the next poll.
 */
function releaseHeldInputs() {
  for (const index of [...heldInputs]) sendInput(index, 0);
  heldInputs.clear();
  for (const key of Object.keys(lastBtnState)) delete lastBtnState[Number(key)];
  for (const key of Object.keys(lastAxisState)) {
    delete lastAxisState[Number(key)];
  }
}

function onFocusIn(e: FocusEvent) {
  if (isTypingInField(e.target)) releaseHeldInputs();
}

watch(showControls, (open) => {
  if (open) releaseHeldInputs();
});

function emitEvent(name: string, payload: unknown) {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  ws.send(`42${JSON.stringify([name, payload])}`);
}

function emitAck(name: string, payload: unknown): Promise<unknown[]> {
  return new Promise((resolve, reject) => {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      reject(new Error("WebSocket closed"));
      return;
    }
    const id = ackSeq++;
    const timeout = window.setTimeout(() => {
      pendingAcks.delete(id);
      reject(new Error("Timeout"));
    }, 8000);
    pendingAcks.set(id, (val) => {
      window.clearTimeout(timeout);
      resolve(Array.isArray(val) ? val : [val]);
    });
    ws.send(`42${id}${JSON.stringify([name, payload])}`);
  });
}

function appendChat(name: string, text: string) {
  const id = nextChatId++;
  chatMessages.value.push({ id, name, text });
  if (chatMessages.value.length > 60) chatMessages.value.shift();
  if (!showChat.value) {
    chatToasts.value.push({ id, name, text });
    window.setTimeout(() => {
      chatToasts.value = chatToasts.value.filter((item) => item.id !== id);
    }, 6000);
  }
}

function handleSendChat() {
  const text = chatInput.value.trim();
  if (!text) return;
  chatInput.value = "";
  const playerName = authStore.user?.username || "Guest";
  emitEvent("data-message", {
    "chat-message": {
      from: myUserid,
      to: "all",
      player_name: playerName,
      message: text,
    },
  });
  appendChat(`P${playerIndex + 1} ${playerName}`, text);
}

function isTypingInField(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (!el) return false;
  const tag = el.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || el.isContentEditable;
}

function onKeyDown(e: KeyboardEvent) {
  if (!activeSession.value) return;
  if (listening.value && listening.value.mode === "key") {
    e.preventDefault();
    e.stopImmediatePropagation();
    if (e.code === "Escape") {
      listening.value = null;
      return;
    }
    keyBinds.value = { ...keyBinds.value, [listening.value.idx]: e.code };
    listening.value = null;
    saveMappings();
    return;
  }
  if (showControls.value || isTypingInField(e.target)) return;
  const ejsIdx = codeToEjs.value[e.code];
  if (ejsIdx !== undefined) {
    e.preventDefault();
    e.stopImmediatePropagation();
    if (!e.repeat) sendInput(ejsIdx, 1);
  }
}

function onKeyUp(e: KeyboardEvent) {
  if (!activeSession.value) return;
  if (showControls.value || isTypingInField(e.target)) return;
  const ejsIdx = codeToEjs.value[e.code];
  if (ejsIdx !== undefined) {
    e.preventDefault();
    e.stopImmediatePropagation();
    sendInput(ejsIdx, 0);
  }
}

function pollGamepads() {
  if (!origGetGamepads || closed) return;
  let pads: (Gamepad | null)[] = [];
  try {
    pads = origGetGamepads.call(navigator) || [];
  } catch {
    return;
  }
  const pad = Array.from(pads).find((p) => p && p.connected);
  if (!pad) return;

  if (listening.value && listening.value.mode === "gp") {
    for (let i = 0; i < pad.buttons.length; i++) {
      if (pad.buttons[i]?.pressed) {
        gpBinds.value = { ...gpBinds.value, [listening.value.idx]: i };
        listening.value = null;
        saveMappings();
        return;
      }
    }
    return;
  }

  for (const b of CTRL_BUTTONS) {
    const gpIdx = gpBinds.value[b.idx];
    if (gpIdx === undefined || gpIdx < 0) continue;
    const pressed = pad.buttons[gpIdx]?.pressed ? 1 : 0;
    if (lastBtnState[b.idx] !== pressed) {
      lastBtnState[b.idx] = pressed;
      sendInput(b.idx, pressed);
    }
  }

  // Left and right analog sticks (EmulatorJS indices 16..23)
  const axes = pad.axes || [];
  const axisMap: [number, number][] = [
    [16, Math.max(0, axes[0] || 0)],
    [17, Math.max(0, -(axes[0] || 0))],
    [18, Math.max(0, axes[1] || 0)],
    [19, Math.max(0, -(axes[1] || 0))],
    [20, Math.max(0, axes[2] || 0)],
    [21, Math.max(0, -(axes[2] || 0))],
    [22, Math.max(0, axes[3] || 0)],
    [23, Math.max(0, -(axes[3] || 0))],
  ];
  for (const [idx, rawVal] of axisMap) {
    const scaled = rawVal > 0.15 ? Math.round(rawVal * 32767) : 0;
    if (lastAxisState[idx] !== scaled) {
      lastAxisState[idx] = scaled;
      sendInput(idx, scaled);
    }
  }
}

async function pollStats() {
  if (!pc || !showStats.value) return;
  try {
    const report = await pc.getStats();
    let fps = 0;
    let width = videoRef.value?.videoWidth || 0;
    let height = videoRef.value?.videoHeight || 0;
    let bytes = 0;
    let lost = 0;
    let rttMs = -1;
    let videoCodec = "";
    let audioCodec = "";
    let protocol = "";
    let candType = "";
    const codecs = new Map<string, string>();
    report.forEach((s) => {
      if (s.type === "codec") codecs.set(s.id, s.mimeType || "");
    });
    report.forEach((s) => {
      if (s.type === "inbound-rtp" && s.kind === "video") {
        fps = Math.round(s.framesPerSecond || 0);
        if (s.frameWidth) width = s.frameWidth;
        if (s.frameHeight) height = s.frameHeight;
        bytes = s.bytesReceived || 0;
        lost = s.packetsLost || 0;
        videoCodec = (codecs.get(s.codecId) || "").replace(/^video\//i, "");
      } else if (s.type === "inbound-rtp" && s.kind === "audio") {
        audioCodec = (codecs.get(s.codecId) || "").replace(/^audio\//i, "");
      } else if (
        s.type === "candidate-pair" &&
        (s.state === "succeeded" || s.nominated)
      ) {
        if (typeof s.currentRoundTripTime === "number") {
          rttMs = Math.round(s.currentRoundTripTime * 1000);
        }
        const local = s.localCandidateId
          ? report.get(s.localCandidateId)
          : null;
        const remote = s.remoteCandidateId
          ? report.get(s.remoteCandidateId)
          : null;
        if (local) {
          protocol = String(local.protocol || "").toUpperCase();
          candType = String(local.candidateType || "");
        }
        if (remote?.candidateType === "relay") candType = "relay (TURN)";
      }
    });
    const now = performance.now();
    let kbps = 0;
    if (prevStatsTs > 0 && now > prevStatsTs && bytes >= prevBytesReceived) {
      kbps = Math.round(
        ((bytes - prevBytesReceived) * 8) / (now - prevStatsTs),
      );
    }
    prevBytesReceived = bytes;
    prevStatsTs = now;
    const res = width && height ? `${width}x${height}` : "-";
    const ping = rttMs >= 0 ? `${rttMs} ms` : "-";
    const codec = `${videoCodec || "H264"}${audioCodec ? ` + ${audioCodec}` : ""}`;
    const route = `${protocol ? ` · ${protocol}` : ""}${candType ? ` (${candType})` : ""}`;
    const lines = [
      `P${playerIndex + 1} · ${res} · ${fps} fps`,
      `Ping: ${ping} · Bitrate: ${kbps} kbps`,
      `Codec: ${codec} · ${t("arena.netplay.statsLoss")}: ${lost} pkt`,
      `WebRTC: ${pc.connectionState}${route}`,
    ];
    if (hostEncoder) lines.push(`Host: ${hostEncoder}`);
    statsLines.value = lines;
  } catch {
    // Ignore transient getStats failures.
  }
}

function applyVolume() {
  if (!videoRef.value) return;
  videoRef.value.volume = muted.value ? 0 : volume.value;
  videoRef.value.muted = muted.value;
}

watch([volume, muted], applyVolume);

function toggleFullscreen() {
  if (document.fullscreenElement) {
    void document.exitFullscreen();
  } else {
    void stageRef.value?.requestFullscreen?.();
  }
}

function onTouchBtn(idx: number, pressed: boolean, e: PointerEvent) {
  e.preventDefault();
  sendInput(idx, pressed ? 1 : 0);
}

async function fetchIceServers(): Promise<RTCIceServer[]> {
  try {
    const resp = await fetch("/api/config", { credentials: "include" });
    if (resp.ok) {
      const data = await resp.json();
      if (
        Array.isArray(data?.EJS_NETPLAY_ICE_SERVERS) &&
        data.EJS_NETPLAY_ICE_SERVERS.length
      ) {
        return data.EJS_NETPLAY_ICE_SERVERS;
      }
    }
  } catch {
    // Fall back to default STUN server.
  }
  return [{ urls: "stun:stun.l.google.com:19302" }];
}

function cleanupSession() {
  closed = true;
  stopMicrophone();
  for (const timer of speakerTimers.values()) {
    window.clearTimeout(timer);
  }
  speakerTimers.clear();
  activeSpeakers.value = [];

  if (gpTimer !== null) {
    window.clearInterval(gpTimer);
    gpTimer = null;
  }
  if (statsTimer !== null) {
    window.clearInterval(statsTimer);
    statsTimer = null;
  }
  if (origGetGamepads) {
    try {
      navigator.getGamepads = origGetGamepads;
    } catch {
      // Ignore readonly navigator property.
    }
    origGetGamepads = null;
  }
  window.removeEventListener("keydown", onKeyDown, true);
  window.removeEventListener("keyup", onKeyUp, true);
  window.removeEventListener("blur", releaseHeldInputs);
  window.removeEventListener("focusin", onFocusIn);
  releaseHeldInputs();

  if (inputDc) {
    try {
      inputDc.close();
    } catch {
      // Ignore close error.
    }
    inputDc = null;
  }
  if (pc) {
    try {
      pc.close();
    } catch {
      // Ignore close error.
    }
    pc = null;
  }
  if (ws) {
    try {
      ws.close();
    } catch {
      // Ignore close error.
    }
    ws = null;
  }
  if (voiceAudioRef.value) {
    voiceAudioRef.value.srcObject = null;
  }
  voiceTransceiver = null;
  mediaStream = null;
  voiceStream = null;
  pendingCands = [];
  pendingAcks.clear();
  hostSid = null;
  hostEncoder = "";
  currentRoster = {};
  everConnected = false;
  hostEnded.value = false;
  remoteDescSet = false;
  prevBytesReceived = 0;
  prevStatsTs = 0;
  statsLines.value = [];
}

async function startSession(session: ActiveNetplaySession) {
  cleanupSession();
  closed = false;
  hostEnded.value = false;
  everConnected = false;
  showWaitOverlay.value = true;
  volume.value = 0.2;
  muted.value = false;
  statusText.value = t("arena.netplay.connecting");
  waitMessage.value = t("arena.netplay.connecting");
  chatMessages.value = [];
  chatToasts.value = [];
  showControls.value = false;
  showChat.value = false;
  showVoicePanel.value = false;
  voiceError.value = "";
  showTouch.value = window.matchMedia("(pointer: coarse)").matches;
  void refreshMicDevices();

  const iceServers = await fetchIceServers();
  if (closed) return;

  // Isolate RomM's own gamepad navigator while guest player is active.
  if (typeof navigator.getGamepads === "function") {
    origGetGamepads = navigator.getGamepads.bind(navigator);
    try {
      navigator.getGamepads = () => [];
    } catch {
      // Ignore if non-writable.
    }
  }
  gpTimer = window.setInterval(pollGamepads, 16);
  statsTimer = window.setInterval(() => {
    void pollStats();
  }, 1000);
  window.addEventListener("keydown", onKeyDown, true);
  window.addEventListener("keyup", onKeyUp, true);
  window.addEventListener("blur", releaseHeldInputs);
  window.addEventListener("focusin", onFocusIn);

  mediaStream = new MediaStream();
  voiceStream = new MediaStream();
  if (videoRef.value) {
    videoRef.value.srcObject = mediaStream;
    applyVolume();
  }
  if (voiceAudioRef.value) {
    voiceAudioRef.value.srcObject = voiceStream;
    voiceAudioRef.value.volume = 1;
  }

  const playerName = authStore.user?.username || "Guest";
  const userid = `${authStore.user?.id || "guest"}-${Math.random().toString(36).slice(2, 7)}`;
  myUserid = userid;

  async function handleOffer(sender: string, offer: RTCSessionDescriptionInit) {
    hostSid = sender;
    if (pc) {
      try {
        pc.close();
      } catch {
        // Ignore close error.
      }
    }
    remoteDescSet = false;
    voiceTransceiver = null;
    pc = new RTCPeerConnection({ iceServers });

    pc.onicecandidate = (ev) => {
      if (ev.candidate) {
        emitEvent("webrtc-signal", {
          target: sender,
          candidate: ev.candidate.toJSON(),
        });
      }
    };

    pc.onconnectionstatechange = () => {
      if (!pc) return;
      if (pc.connectionState === "connected") {
        everConnected = true;
      }
      if (!hostEnded.value) {
        statusText.value = `P${playerIndex + 1} · WebRTC: ${pc.connectionState}`;
      }
      // "disconnected" is often a short network drop; it becomes "failed" when
      // it doesn't recover.
      if (
        everConnected &&
        !closed &&
        (pc.connectionState === "failed" || pc.connectionState === "closed")
      ) {
        markHostEnded();
      }
    };

    pc.ontrack = (ev) => {
      if (hostEnded.value) return;
      const streamId = ev.streams?.[0]?.id || "";
      const isVoice =
        ev.track.kind === "audio" &&
        (streamId === "romp-voice" ||
          ev.track.id === "voice" ||
          (mediaStream?.getAudioTracks().length ?? 0) > 0);
      if (isVoice) {
        if (!voiceStream) voiceStream = new MediaStream();
        voiceStream.addTrack(ev.track);
        if (voiceAudioRef.value) {
          voiceAudioRef.value.srcObject = voiceStream;
          void voiceAudioRef.value.play().catch(() => {});
        }
        return;
      }
      if (!mediaStream) mediaStream = new MediaStream();
      mediaStream.addTrack(ev.track);
      if (videoRef.value) {
        videoRef.value.srcObject = mediaStream;
        applyVolume();
        void videoRef.value.play().catch(() => {});
      }
      showWaitOverlay.value = false;
    };

    pc.ondatachannel = (ev) => {
      if (ev.channel.label !== "inputs") return;
      inputDc = ev.channel;
      inputDc.onmessage = (m) => {
        try {
          const parsed = JSON.parse(String(m.data));
          if (parsed && parsed.type === "host-left") {
            markHostEnded();
          } else if (parsed && parsed.type === "host-info" && parsed.encoder) {
            hostEncoder = String(parsed.encoder);
          } else if (
            parsed &&
            parsed.type === "voice-speaking" &&
            typeof parsed.slot === "number"
          ) {
            markSpeaker(parsed.slot, parsed.player_name);
          }
        } catch {
          // Ignore non-JSON control messages.
        }
      };
    };

    await pc.setRemoteDescription(new RTCSessionDescription(offer));
    remoteDescSet = true;

    // Configure 2nd audio transceiver (romp-voice) as sendrecv before createAnswer()
    const audioTransceivers = pc
      .getTransceivers()
      .filter((tr) => tr.receiver?.track?.kind === "audio");
    const lastAudio = audioTransceivers.at(-1);
    if (audioTransceivers.length >= 2 && lastAudio) {
      voiceTransceiver = lastAudio;
      lastAudio.direction = "sendrecv";
      if (micEnabled.value && micProcessedTrack && lastAudio.sender) {
        try {
          await lastAudio.sender.replaceTrack(micProcessedTrack);
        } catch {
          // Ignore replaceTrack error before connection.
        }
      }
    }

    while (pendingCands.length) {
      const c = pendingCands.shift();
      if (c) {
        try {
          await pc.addIceCandidate(new RTCIceCandidate(c));
        } catch {
          // Ignore stale ICE candidate.
        }
      }
    }
    const answer = await pc.createAnswer();
    await pc.setLocalDescription(answer);
    emitEvent("webrtc-signal", {
      target: sender,
      answer: { type: "answer", sdp: answer.sdp },
    });
  }

  const wsProto = location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${wsProto}//${location.host}/netplay/socket.io/?EIO=4&transport=websocket`;
  ws = new WebSocket(wsUrl);

  ws.onmessage = async (ev) => {
    const msg = String(ev.data || "");
    if (msg === "2") {
      ws?.send("3");
      return;
    }
    if (msg.startsWith("0")) {
      ws?.send("40");
      return;
    }
    if (msg.startsWith("40")) {
      try {
        const ack = await emitAck("join-room", {
          extra: {
            domain: location.host,
            game_id: session.room.game_id,
            room_name: session.room.room_name,
            player_name: playerName,
            userid,
            sessionid: session.room.session_id,
          },
          password: session.password || "",
        });
        if (ack && ack[0]) {
          waitMessage.value = `${t("arena.netplay.wrongPassword")} (${String(ack[0])})`;
          statusText.value = t("arena.netplay.disconnected");
          return;
        }
        const roster = (
          ack && ack[1] && typeof ack[1] === "object" ? ack[1] : {}
        ) as Record<string, RosterMember>;
        currentRoster = roster;
        const keys = Object.keys(roster);
        const myIdx = keys.indexOf(userid);
        if (myIdx >= 0) playerIndex = myIdx;
        const firstSid = keys[0] ? roster[keys[0]]?.socketId : undefined;
        if (firstSid) hostSid = firstSid;
        statusText.value = `P${playerIndex + 1} · ${t("arena.netplay.waitingVideo")}`;
        waitMessage.value = `P${playerIndex + 1} (${playerName}) · ${t("arena.netplay.waitingVideo")}`;
        window.setTimeout(() => {
          if (!pc && !closed && hostSid) {
            emitEvent("webrtc-signal", {
              target: hostSid,
              requestRenegotiate: true,
            });
          }
        }, 2500);
      } catch (err) {
        waitMessage.value = err instanceof Error ? err.message : String(err);
      }
      return;
    }
    if (msg.startsWith("43")) {
      const m = msg.match(/^43(\d+)([\s\S]*)$/);
      if (m) {
        const cb = pendingAcks.get(Number(m[1]));
        if (cb) {
          pendingAcks.delete(Number(m[1]));
          try {
            cb(JSON.parse(m[2] ?? ""));
          } catch {
            cb([]);
          }
        }
      }
      return;
    }
    if (msg.startsWith("42")) {
      let arr: unknown[];
      try {
        arr = JSON.parse(msg.slice(2));
      } catch {
        return;
      }
      const [evName, data] = arr as [
        string,
        Record<string, unknown> | undefined,
      ];
      if (evName === "users-updated" && data && typeof data === "object") {
        currentRoster = data as Record<string, RosterMember>;
        const keys = Object.keys(currentRoster);
        const idx = keys.indexOf(userid);
        if (idx >= 0) playerIndex = idx;
        const first = keys[0] ? currentRoster[keys[0]] : undefined;
        if (!hostSid && first?.socketId) {
          hostSid = first.socketId;
        } else if (
          hostSid &&
          !keys.some((k) => currentRoster[k]?.socketId === hostSid)
        ) {
          markHostEnded();
        }
      } else if (evName === "webrtc-signal" && data) {
        if (data.offer && typeof data.sender === "string") {
          handleOffer(
            data.sender,
            data.offer as RTCSessionDescriptionInit,
          ).catch((e) => {
            waitMessage.value = e instanceof Error ? e.message : String(e);
          });
        } else if (data.candidate) {
          const cand = data.candidate as RTCIceCandidateInit;
          if (remoteDescSet && pc) {
            void pc.addIceCandidate(new RTCIceCandidate(cand)).catch(() => {});
          } else {
            pendingCands.push(cand);
          }
        }
      } else if (evName === "data-message" && data && data["chat-message"]) {
        const c = data["chat-message"] as {
          from?: string;
          player_name?: string;
          message?: string;
        };
        if (c.message) {
          const name = c.player_name || "Player";
          const prefix = resolveSlotPrefix(c.from, name);
          appendChat(`${prefix}${name}`, c.message);
        }
      }
    }
  };

  ws.onerror = () => {
    waitMessage.value = t("arena.netplay.disconnected");
  };

  ws.onclose = () => {
    if (!closed && !hostEnded.value) {
      statusText.value = t("arena.netplay.disconnected");
      waitMessage.value = t("arena.netplay.disconnected");
      showWaitOverlay.value = true;
    }
  };
}

watch(
  activeSession,
  (session) => {
    if (session) {
      void startSession(session);
    } else {
      cleanupSession();
    }
  },
  { immediate: true },
);

onBeforeUnmount(() => {
  cleanupSession();
});
</script>

<template>
  <Teleport to="body">
    <div v-if="activeSession" ref="stageRef" class="arena-npp-overlay">
      <header class="arena-npp-bar">
        <div class="arena-npp-title">
          <span class="arena-npp-dot" :class="{ 'is-ended': hostEnded }" />
          <span class="arena-npp-rom">
            {{ activeSession.room.rom_name || activeSession.room.room_name }}
          </span>
          <span class="arena-npp-status">{{ statusText }}</span>
        </div>

        <div class="arena-npp-tools">
          <label class="arena-npp-vol" :title="t('arena.netplay.volume')">
            <button
              type="button"
              class="arena-npp-tool-btn"
              @click="muted = !muted"
            >
              {{ muted || volume === 0 ? "🔇" : "🔊" }}
            </button>
            <input
              v-model.number="volume"
              type="range"
              min="0"
              max="1"
              step="0.05"
              class="arena-npp-range"
            />
          </label>

          <button
            type="button"
            class="arena-npp-tool-btn"
            :class="{ 'is-active': micEnabled }"
            @click="toggleMic"
          >
            {{ micEnabled ? "🎤 Mic: On" : "🎤 Mic: Off" }}
          </button>

          <button
            type="button"
            class="arena-npp-tool-btn"
            :class="{ 'is-active': showVoicePanel }"
            :title="t('arena.netplay.voice')"
            @click="
              showVoicePanel = !showVoicePanel;
              if (showVoicePanel) refreshMicDevices();
            "
          >
            ⚙️
          </button>

          <button
            type="button"
            class="arena-npp-tool-btn"
            :class="{ 'is-active': showStats }"
            @click="showStats = !showStats"
          >
            {{ t("arena.netplay.stats") }}
          </button>

          <button
            type="button"
            class="arena-npp-tool-btn"
            :class="{ 'is-active': showChat }"
            @click="showChat = !showChat"
          >
            {{ t("arena.netplay.chat") }}
          </button>

          <button
            type="button"
            class="arena-npp-tool-btn"
            :class="{ 'is-active': showControls }"
            @click="showControls = !showControls"
          >
            {{ t("arena.netplay.controls") }}
          </button>

          <button
            type="button"
            class="arena-npp-tool-btn"
            :class="{ 'is-active': showTouch }"
            @click="showTouch = !showTouch"
          >
            {{ t("arena.netplay.touch") }}
          </button>

          <button
            type="button"
            class="arena-npp-tool-btn"
            :title="t('arena.netplay.fullscreen')"
            @click="toggleFullscreen"
          >
            ⛶
          </button>

          <button
            type="button"
            class="arena-npp-tool-btn arena-npp-tool-btn--leave"
            @click="lobby.leaveSession()"
          >
            {{ t("arena.netplay.leave") }}
          </button>
        </div>
      </header>

      <div class="arena-npp-stage">
        <video ref="videoRef" class="arena-npp-video" autoplay playsinline />
        <audio ref="voiceAudioRef" autoplay playsinline style="display: none" />

        <!-- Unified top-left HUD column: Stats -> Voice Speakers -> Chat Toasts -->
        <div class="arena-npp-hud-col">
          <div v-if="showStats && statsLines.length" class="arena-npp-stats">
            <div v-for="(line, i) in statsLines" :key="i">{{ line }}</div>
          </div>

          <div v-if="activeSpeakers.length" class="arena-npp-speakers">
            <div
              v-for="sp in activeSpeakers"
              :key="sp.slot"
              class="arena-npp-speaker-pill"
            >
              <span class="arena-npp-speaker-dot" />
              <span>{{ sp.label }}</span>
            </div>
          </div>

          <div v-if="!showChat && chatToasts.length" class="arena-npp-toasts">
            <div
              v-for="toast in chatToasts"
              :key="toast.id"
              class="arena-npp-toast"
            >
              <strong>{{ toast.name }}:</strong> {{ toast.text }}
            </div>
          </div>
        </div>

        <!-- Voice settings popover -->
        <aside v-if="showVoicePanel" class="arena-npp-voice-panel">
          <div class="arena-npp-voice-head">
            <strong>{{ t("arena.netplay.voice") }}</strong>
            <button
              type="button"
              class="arena-npp-tool-btn"
              @click="showVoicePanel = false"
            >
              {{ t("arena.netplay.close") }}
            </button>
          </div>
          <div class="arena-npp-voice-row">
            <label class="arena-npp-voice-label">
              {{ t("arena.netplay.micDevice") }}
            </label>
            <select v-model="selectedMicId" class="arena-npp-voice-select">
              <option value="">Default</option>
              <option
                v-for="dev in micDevices"
                :key="dev.deviceId"
                :value="dev.deviceId"
              >
                {{ dev.label || `Mic ${dev.deviceId.slice(0, 6)}` }}
              </option>
            </select>
          </div>
          <div class="arena-npp-voice-row">
            <label class="arena-npp-voice-label">
              {{ t("arena.netplay.micGain") }}: {{ Math.round(micGain * 100) }}%
            </label>
            <input
              v-model.number="micGain"
              type="range"
              min="0.2"
              max="1.5"
              step="0.1"
              class="arena-npp-range arena-npp-range--wide"
            />
          </div>
          <div class="arena-npp-voice-row">
            <span class="arena-npp-voice-label">
              {{ t("arena.netplay.noiseGate") }}
            </span>
            <div class="arena-npp-gate-btns">
              <button
                v-for="lvl in ['low', 'medium', 'high'] as const"
                :key="lvl"
                type="button"
                class="arena-npp-tool-btn"
                :class="{ 'is-active': noiseGate === lvl }"
                @click="noiseGate = lvl"
              >
                {{
                  lvl === "low"
                    ? t("arena.netplay.gateLow")
                    : lvl === "medium"
                      ? t("arena.netplay.gateMedium")
                      : t("arena.netplay.gateHigh")
                }}
              </button>
            </div>
          </div>
          <p v-if="voiceError" class="arena-npp-voice-err">{{ voiceError }}</p>
        </aside>

        <div v-if="showWaitOverlay" class="arena-npp-wait">
          <div v-if="!hostEnded" class="arena-npp-spinner" />
          <p class="arena-npp-wait-text">{{ waitMessage }}</p>
          <button
            v-if="hostEnded"
            type="button"
            class="arena-npp-tool-btn arena-npp-tool-btn--leave"
            @click="lobby.leaveSession()"
          >
            {{ t("arena.netplay.leaveRoom") }}
          </button>
        </div>

        <!-- Collapsible chat drawer -->
        <aside v-if="showChat" class="arena-npp-chat">
          <div class="arena-npp-chat-list">
            <div
              v-for="m in chatMessages"
              :key="m.id"
              class="arena-npp-chat-msg"
            >
              <strong>{{ m.name }}:</strong> {{ m.text }}
            </div>
          </div>
          <form class="arena-npp-chat-form" @submit.prevent="handleSendChat">
            <input
              v-model="chatInput"
              type="text"
              class="arena-npp-chat-input"
              :placeholder="t('arena.netplay.chatPlaceholder')"
            />
            <button type="submit" class="arena-npp-tool-btn is-active">
              {{ t("arena.netplay.send") }}
            </button>
          </form>
        </aside>

        <!-- Remappable controls overlay -->
        <div
          v-if="showControls"
          class="arena-npp-controls-backdrop"
          @click.self="showControls = false"
        >
          <div class="arena-npp-controls-modal">
            <div class="arena-npp-controls-head">
              <h3>{{ t("arena.netplay.controlsTitle") }}</h3>
              <div class="arena-npp-controls-tabs">
                <button
                  type="button"
                  class="arena-npp-tool-btn"
                  :class="{ 'is-active': controlsTab === 'key' }"
                  @click="
                    controlsTab = 'key';
                    listening = null;
                  "
                >
                  {{ t("arena.netplay.keyboardTab") }}
                </button>
                <button
                  type="button"
                  class="arena-npp-tool-btn"
                  :class="{ 'is-active': controlsTab === 'gp' }"
                  @click="
                    controlsTab = 'gp';
                    listening = null;
                  "
                >
                  {{ t("arena.netplay.gamepadTab") }}
                </button>
              </div>
            </div>

            <div class="arena-npp-controls-grid">
              <div
                v-for="btn in CTRL_BUTTONS"
                :key="btn.idx"
                class="arena-npp-bind-row"
              >
                <span>{{ btn.label }}</span>
                <button
                  type="button"
                  class="arena-npp-bind-btn"
                  :class="{
                    'is-listening':
                      listening?.mode === controlsTab &&
                      listening?.idx === btn.idx,
                  }"
                  @click="listening = { mode: controlsTab, idx: btn.idx }"
                >
                  <template
                    v-if="
                      listening?.mode === controlsTab &&
                      listening?.idx === btn.idx
                    "
                  >
                    {{
                      controlsTab === "key"
                        ? t("arena.netplay.pressKey")
                        : t("arena.netplay.pressButton")
                    }}
                  </template>
                  <template v-else-if="controlsTab === 'key'">
                    {{ formatKey(keyBinds[btn.idx] || "") }}
                  </template>
                  <template v-else>
                    Btn {{ gpBinds[btn.idx] ?? "-" }}
                  </template>
                </button>
              </div>
            </div>

            <div class="arena-npp-controls-foot">
              <button
                type="button"
                class="arena-npp-tool-btn"
                @click="resetMappings"
              >
                {{ t("arena.netplay.resetDefaults") }}
              </button>
              <button
                type="button"
                class="arena-npp-tool-btn is-active"
                @click="
                  showControls = false;
                  listening = null;
                "
              >
                {{ t("arena.netplay.close") }}
              </button>
            </div>
          </div>
        </div>

        <!-- Multi-touch virtual gamepad -->
        <div v-if="showTouch" class="arena-npp-touch">
          <div class="arena-npp-touch-left">
            <div class="arena-npp-shoulders">
              <button
                type="button"
                class="arena-npp-tbtn arena-npp-tbtn--sm"
                @pointerdown="onTouchBtn(10, true, $event)"
                @pointerup="onTouchBtn(10, false, $event)"
                @pointercancel="onTouchBtn(10, false, $event)"
              >
                L
              </button>
            </div>
            <div class="arena-npp-dpad">
              <span />
              <button
                type="button"
                class="arena-npp-tbtn"
                @pointerdown="onTouchBtn(4, true, $event)"
                @pointerup="onTouchBtn(4, false, $event)"
                @pointercancel="onTouchBtn(4, false, $event)"
              >
                ▲
              </button>
              <span />
              <button
                type="button"
                class="arena-npp-tbtn"
                @pointerdown="onTouchBtn(6, true, $event)"
                @pointerup="onTouchBtn(6, false, $event)"
                @pointercancel="onTouchBtn(6, false, $event)"
              >
                ◀
              </button>
              <span />
              <button
                type="button"
                class="arena-npp-tbtn"
                @pointerdown="onTouchBtn(7, true, $event)"
                @pointerup="onTouchBtn(7, false, $event)"
                @pointercancel="onTouchBtn(7, false, $event)"
              >
                ▶
              </button>
              <span />
              <button
                type="button"
                class="arena-npp-tbtn"
                @pointerdown="onTouchBtn(5, true, $event)"
                @pointerup="onTouchBtn(5, false, $event)"
                @pointercancel="onTouchBtn(5, false, $event)"
              >
                ▼
              </button>
              <span />
            </div>
          </div>

          <div class="arena-npp-touch-center">
            <button
              type="button"
              class="arena-npp-tbtn arena-npp-tbtn--pill"
              @pointerdown="onTouchBtn(2, true, $event)"
              @pointerup="onTouchBtn(2, false, $event)"
              @pointercancel="onTouchBtn(2, false, $event)"
            >
              SEL
            </button>
            <button
              type="button"
              class="arena-npp-tbtn arena-npp-tbtn--pill"
              @pointerdown="onTouchBtn(3, true, $event)"
              @pointerup="onTouchBtn(3, false, $event)"
              @pointercancel="onTouchBtn(3, false, $event)"
            >
              START
            </button>
          </div>

          <div class="arena-npp-touch-right">
            <div class="arena-npp-shoulders">
              <button
                type="button"
                class="arena-npp-tbtn arena-npp-tbtn--sm"
                @pointerdown="onTouchBtn(11, true, $event)"
                @pointerup="onTouchBtn(11, false, $event)"
                @pointercancel="onTouchBtn(11, false, $event)"
              >
                R
              </button>
            </div>
            <div class="arena-npp-face">
              <span />
              <button
                type="button"
                class="arena-npp-tbtn arena-npp-tbtn--round"
                @pointerdown="onTouchBtn(9, true, $event)"
                @pointerup="onTouchBtn(9, false, $event)"
                @pointercancel="onTouchBtn(9, false, $event)"
              >
                X
              </button>
              <span />
              <button
                type="button"
                class="arena-npp-tbtn arena-npp-tbtn--round"
                @pointerdown="onTouchBtn(1, true, $event)"
                @pointerup="onTouchBtn(1, false, $event)"
                @pointercancel="onTouchBtn(1, false, $event)"
              >
                Y
              </button>
              <span />
              <button
                type="button"
                class="arena-npp-tbtn arena-npp-tbtn--round"
                @pointerdown="onTouchBtn(8, true, $event)"
                @pointerup="onTouchBtn(8, false, $event)"
                @pointercancel="onTouchBtn(8, false, $event)"
              >
                A
              </button>
              <span />
              <button
                type="button"
                class="arena-npp-tbtn arena-npp-tbtn--round"
                @pointerdown="onTouchBtn(0, true, $event)"
                @pointerup="onTouchBtn(0, false, $event)"
                @pointercancel="onTouchBtn(0, false, $event)"
              >
                B
              </button>
              <span />
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.arena-npp-overlay {
  position: fixed;
  inset: 0;
  z-index: 2700;
  display: flex;
  flex-direction: column;
  background: #06080f;
  color: #f1f5f9;
}

.arena-npp-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 14px;
  background: rgba(12, 16, 28, 0.96);
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  flex-wrap: wrap;
}

.arena-npp-title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.arena-npp-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #84cc16;
  box-shadow: 0 0 8px #84cc16;
  flex-shrink: 0;
}

.arena-npp-dot.is-ended {
  background: #ef4444;
  box-shadow: 0 0 8px #ef4444;
}

.arena-npp-rom {
  font-weight: 700;
  font-size: 0.92rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-npp-status {
  font-size: 0.78rem;
  opacity: 0.75;
}

.arena-npp-tools {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.arena-npp-vol {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.arena-npp-range {
  width: 68px;
  accent-color: #84cc16;
}

.arena-npp-range--wide {
  width: 100%;
}

.arena-npp-tool-btn {
  padding: 5px 10px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.06);
  color: #f1f5f9;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}

.arena-npp-tool-btn:hover {
  background: rgba(255, 255, 255, 0.14);
}

.arena-npp-tool-btn.is-active {
  background: rgba(132, 204, 22, 0.2);
  border-color: rgba(132, 204, 22, 0.6);
  color: #d9f99d;
}

.arena-npp-tool-btn--leave {
  background: rgba(239, 68, 68, 0.2);
  border-color: rgba(239, 68, 68, 0.5);
  color: #fecaca;
}

.arena-npp-tool-btn--leave:hover {
  background: rgba(239, 68, 68, 0.35);
}

.arena-npp-stage {
  position: relative;
  flex: 1 1 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: #000;
}

.arena-npp-video {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.arena-npp-hud-col {
  position: absolute;
  top: 10px;
  left: 12px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  max-width: min(380px, 84vw);
  pointer-events: none;
}

.arena-npp-stats {
  padding: 8px 12px;
  border-radius: 10px;
  background: var(--r-color-overlay-scrim-strong);
  border: 1px solid color-mix(in srgb, var(--r-color-info) 35%, transparent);
  color: var(--r-color-overlay-fg);
  font:
    600 0.76rem/1.5 ui-monospace,
    SFMono-Regular,
    Menlo,
    monospace;
  white-space: nowrap;
  backdrop-filter: blur(6px);
}

.arena-npp-speakers {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 5px;
}

.arena-npp-speaker-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(12, 16, 28, 0.86);
  border: 1px solid rgba(132, 204, 22, 0.55);
  font-size: 0.78rem;
  font-weight: 600;
  color: #d9f99d;
}

.arena-npp-speaker-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #84cc16;
  box-shadow: 0 0 6px #84cc16;
}

.arena-npp-voice-panel {
  position: absolute;
  top: 12px;
  right: 12px;
  width: min(270px, 86vw);
  padding: 12px;
  border-radius: 12px;
  background: rgba(12, 16, 28, 0.94);
  border: 1px solid rgba(255, 255, 255, 0.14);
  display: flex;
  flex-direction: column;
  gap: 10px;
  z-index: 4;
}

.arena-npp-voice-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 0.85rem;
}

.arena-npp-voice-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.arena-npp-voice-label {
  font-size: 0.76rem;
  opacity: 0.85;
}

.arena-npp-voice-select {
  padding: 5px 8px;
  border-radius: 7px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: rgba(0, 0, 0, 0.45);
  color: inherit;
  font-size: 0.78rem;
}

.arena-npp-gate-btns {
  display: flex;
  gap: 6px;
}

.arena-npp-voice-err {
  margin: 0;
  font-size: 0.74rem;
  color: #fca5a5;
}

.arena-npp-wait {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  background: rgba(6, 8, 15, 0.85);
}

.arena-npp-spinner {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: 3px solid rgba(132, 204, 22, 0.25);
  border-top-color: #84cc16;
  animation: arena-npp-spin 0.8s linear infinite;
}

@keyframes arena-npp-spin {
  to {
    transform: rotate(360deg);
  }
}

.arena-npp-wait-text {
  margin: 0;
  font-size: 0.92rem;
  opacity: 0.9;
}

.arena-npp-toasts {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.arena-npp-toast {
  padding: 6px 10px;
  border-radius: 8px;
  background: rgba(12, 16, 28, 0.86);
  border: 1px solid rgba(255, 255, 255, 0.14);
  font-size: 0.82rem;
}

.arena-npp-chat {
  position: absolute;
  top: 12px;
  right: 12px;
  bottom: 12px;
  width: min(320px, 86vw);
  display: flex;
  flex-direction: column;
  border-radius: 12px;
  background: rgba(12, 16, 28, 0.92);
  border: 1px solid rgba(255, 255, 255, 0.14);
  overflow: hidden;
}

.arena-npp-chat-list {
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 0.82rem;
}

.arena-npp-chat-form {
  display: flex;
  gap: 6px;
  padding: 8px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.arena-npp-chat-input {
  flex: 1 1 auto;
  min-width: 0;
  padding: 6px 9px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  background: rgba(0, 0, 0, 0.4);
  color: inherit;
  font-size: 0.82rem;
}

.arena-npp-controls-backdrop {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(0, 0, 0, 0.65);
}

.arena-npp-controls-modal {
  width: min(500px, 100%);
  max-height: 80vh;
  display: flex;
  flex-direction: column;
  border-radius: 14px;
  background: #111827;
  border: 1px solid rgba(255, 255, 255, 0.14);
  padding: 16px;
  gap: 12px;
}

.arena-npp-controls-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.arena-npp-controls-head h3 {
  margin: 0;
  font-size: 0.98rem;
}

.arena-npp-controls-tabs {
  display: flex;
  gap: 6px;
}

.arena-npp-controls-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(195px, 1fr));
  gap: 8px;
  overflow-y: auto;
}

.arena-npp-bind-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.04);
  font-size: 0.8rem;
}

.arena-npp-bind-btn {
  padding: 4px 8px;
  border-radius: 6px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: rgba(0, 0, 0, 0.35);
  color: inherit;
  font-size: 0.75rem;
  cursor: pointer;
}

.arena-npp-bind-btn.is-listening {
  border-color: #84cc16;
  color: #d9f99d;
}

.arena-npp-controls-foot {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.arena-npp-touch {
  position: absolute;
  inset: auto 0 10px 0;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  padding: 0 14px;
  pointer-events: none;
  user-select: none;
  touch-action: none;
}

.arena-npp-touch-left,
.arena-npp-touch-right,
.arena-npp-touch-center {
  pointer-events: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.arena-npp-touch-center {
  flex-direction: row;
  align-items: center;
}

.arena-npp-dpad,
.arena-npp-face {
  display: grid;
  grid-template-columns: repeat(3, 44px);
  grid-template-rows: repeat(3, 44px);
  gap: 4px;
}

.arena-npp-shoulders {
  display: flex;
  justify-content: center;
}

.arena-npp-tbtn {
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.25);
  background: rgba(15, 23, 42, 0.65);
  color: #f8fafc;
  font-weight: 700;
  font-size: 0.85rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  touch-action: none;
}

.arena-npp-tbtn:active {
  background: rgba(132, 204, 22, 0.45);
}

.arena-npp-tbtn--round {
  border-radius: 50%;
}

.arena-npp-tbtn--sm {
  width: 68px;
  height: 30px;
  font-size: 0.78rem;
}

.arena-npp-tbtn--pill {
  padding: 6px 12px;
  border-radius: 999px;
  font-size: 0.72rem;
}
</style>
