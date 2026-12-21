import { watch } from "vue";
import i18n from "@/locales";
import enUS from "@/arena/locales/en_US.json";
import ptBR from "@/arena/locales/pt_BR.json";

const ARENA_MESSAGES: Record<string, Record<string, unknown>> = {
  en_US: enUS,
  en_GB: enUS,
  pt_BR: ptBR,
};

function mergeForLocale(locale: string): void {
  const messages = ARENA_MESSAGES[locale] ?? enUS;
  i18n.global.mergeLocaleMessage(locale, { arena: messages });
}

export function registerArenaLocales(): void {
  mergeForLocale("en_US");
  mergeForLocale("pt_BR");
  mergeForLocale(String(i18n.global.locale.value));

  watch(
    () => i18n.global.locale.value,
    (locale) => {
      mergeForLocale(String(locale));
    },
  );
}
