/**
 * Master volume/mute fix for EmulatorJS (including Netplay sessions).
 *
 * Some EmulatorJS cores route WebAudio buffers straight to `ctx.destination`
 * instead of the emulator's internal gain node, ignoring the volume slider and
 * mute toggle. Installing this before `installNetplayHostAudioTap()` routes
 * local playback through a per-context GainNode while keeping the outer
 * Netplay audio capture tap at full level for remote guests.
 */

interface ArenaAudioContext extends BaseAudioContext {
  __arenaEjsMasterGain?: GainNode;
}

interface ArenaEjsEmulator {
  muted?: boolean;
  volume?: number;
  setVolume?: (value: number) => unknown;
  __arenaVolHooked?: boolean;
}

const CONTEXTS: ArenaAudioContext[] = [];
let installed = false;
let syncTimer: number | null = null;
let lastKey = "";

function isEjsRoute(): boolean {
  return /\/ejs(?:[/?#]|$)/.test(window.location.pathname);
}

function getEmulator(): ArenaEjsEmulator | undefined {
  return (window as unknown as { EJS_emulator?: ArenaEjsEmulator })
    .EJS_emulator;
}

function currentVolume(): number {
  const emu = getEmulator();
  if (!emu) return 0.5;
  if (emu.muted) return 0;
  const vol = Number(emu.volume);
  return Number.isFinite(vol) ? Math.max(0, Math.min(1, vol)) : 0.5;
}

function applyVolume(value: number): void {
  const clamped = Math.max(0, Math.min(1, Number(value)));
  if (!Number.isFinite(clamped)) return;

  for (let i = CONTEXTS.length - 1; i >= 0; i--) {
    const ctx = CONTEXTS[i];
    if (!ctx || ctx.state === "closed") {
      CONTEXTS.splice(i, 1);
      continue;
    }
    const mg = ctx.__arenaEjsMasterGain;
    if (mg) {
      try {
        mg.gain.setValueAtTime(clamped, ctx.currentTime);
      } catch {
        // Ignore scheduling errors on suspended contexts.
      }
      try {
        mg.gain.value = clamped;
      } catch {
        // Ignore immutable gain failures.
      }
    }
  }
}

function syncEmulatorVolume(): void {
  if (!isEjsRoute()) return;
  const emu = getEmulator();
  if (!emu) return;

  if (typeof emu.setVolume === "function" && !emu.__arenaVolHooked) {
    emu.__arenaVolHooked = true;
    const origSetVolume = emu.setVolume;
    emu.setVolume = function patchedSetVolume(
      this: ArenaEjsEmulator,
      val: number,
    ) {
      const result = origSetVolume.apply(this, [val]);
      const num = Number(val);
      if (Number.isFinite(num)) {
        this.muted = num === 0;
        applyVolume(num);
        lastKey = `${this.muted ? "1" : "0"}:${num}`;
      }
      return result;
    };
  }

  const vol = currentVolume();
  const key = `${emu.muted ? "1" : "0"}:${vol}`;
  if (key !== lastKey) {
    lastKey = key;
    applyVolume(vol);
  }
}

export function installEmulatorJsVolumeFix(): void {
  if (installed) {
    syncEmulatorVolume();
    return;
  }
  if (
    typeof window === "undefined" ||
    typeof window.AudioNode === "undefined" ||
    !window.AudioNode.prototype.connect
  ) {
    return;
  }

  installed = true;
  const origConnect = window.AudioNode.prototype.connect;
  const origDisconnect = window.AudioNode.prototype.disconnect;

  window.AudioNode.prototype.connect = function patchedConnect(
    this: AudioNode,
    destination: AudioNode | AudioParam,
    ...rest: unknown[]
  ): AudioNode | void {
    const ctx = this.context as ArenaAudioContext | undefined;
    if (
      isEjsRoute() &&
      ctx &&
      destination === ctx.destination &&
      this !== ctx.__arenaEjsMasterGain
    ) {
      let mg = ctx.__arenaEjsMasterGain;
      if (!mg) {
        mg = ctx.createGain();
        const vol = currentVolume();
        try {
          mg.gain.setValueAtTime(vol, ctx.currentTime);
        } catch {
          // Ignore scheduling errors on suspended contexts.
        }
        mg.gain.value = vol;
        ctx.__arenaEjsMasterGain = mg;
        Reflect.apply(origConnect, mg, [ctx.destination]);
        CONTEXTS.push(ctx);
      }
      Reflect.apply(origConnect, this, [mg, ...rest]);
      return destination as AudioNode;
    }
    return Reflect.apply(origConnect, this, [destination, ...rest]) as
      | AudioNode
      | void;
  } as typeof window.AudioNode.prototype.connect;

  if (origDisconnect) {
    window.AudioNode.prototype.disconnect = function patchedDisconnect(
      this: AudioNode,
      destination?: unknown,
      ...rest: unknown[]
    ): void {
      const ctx = this.context as ArenaAudioContext | undefined;
      if (
        ctx &&
        destination === ctx.destination &&
        ctx.__arenaEjsMasterGain &&
        this !== ctx.__arenaEjsMasterGain
      ) {
        Reflect.apply(origDisconnect, this, [
          ctx.__arenaEjsMasterGain,
          ...rest,
        ]);
        return;
      }
      Reflect.apply(
        origDisconnect,
        this,
        destination === undefined ? [] : [destination, ...rest],
      );
    } as typeof window.AudioNode.prototype.disconnect;
  }

  if (syncTimer === null) {
    syncTimer = window.setInterval(syncEmulatorVolume, 250);
  }
  syncEmulatorVolume();
}
