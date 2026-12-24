import { watch } from "vue";
import i18n, { loadLocale } from "@/locales";

type Messages = Record<string, unknown>;

// One file per upstream locale; en_GB reuses en_US, anything missing falls back to English.
const modules = import.meta.glob<{ default: Messages }>("./*.json", {
  eager: true,
});

export const ARENA_MESSAGES: Record<string, Messages> = {};
for (const [path, mod] of Object.entries(modules)) {
  const locale = path.match(/\.\/([A-Za-z_]+)\.json$/)?.[1];
  if (locale) ARENA_MESSAGES[locale] = mod.default;
}
const ENGLISH: Messages = ARENA_MESSAGES.en_US ?? {};
ARENA_MESSAGES.en_GB ??= ENGLISH;

// Upstream's loadLocale replaces a locale's whole bundle when it lands, so
// the Arena strings are merged only after it, or they would be wiped.
export async function mergeArenaLocale(locale: string): Promise<void> {
  await loadLocale(locale);
  const messages = ARENA_MESSAGES[locale] ?? ENGLISH;
  i18n.global.mergeLocaleMessage(locale, { arena: messages });
}

export function registerArenaLocales(): void {
  void mergeArenaLocale("en_US");
  void mergeArenaLocale(String(i18n.global.locale.value));

  watch(
    () => i18n.global.locale.value,
    (locale) => {
      void mergeArenaLocale(String(locale));
    },
  );
}
