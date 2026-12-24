/**
 * RomM Arena frontend modular entrypoint.
 *
 * Keeps all Arena UI extensions (themes, branding, status dashboard, guide,
 * rankings, i18n) isolated under `frontend/src/arena/` to minimize upstream
 * merge conflicts.
 */
import { registerArenaLocales } from "@/arena/locales";
import { startPresenceTracker } from "@/arena/presenceTracker";
import { useArenaStore } from "@/arena/store";
import "@/arena/themes/neon.css";

export const ARENA_VERSION = "0.2.0-dev";

export async function initArena(): Promise<void> {
  document.documentElement.dataset.arena = "enabled";
  registerArenaLocales();
  const arenaStore = useArenaStore();
  await arenaStore.fetchConfig();
  startPresenceTracker();
}
