import { describe, expect, it } from "vitest";
import { ARENA_MESSAGES, mergeArenaLocale } from "@/arena/locales";
import i18n, { availableLocales, loadLocale } from "@/locales";

type Tree = { [key: string]: string | Tree };

function flatten(tree: Tree, prefix = ""): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [key, value] of Object.entries(tree)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") out[path] = value;
    else Object.assign(out, flatten(value, path));
  }
  return out;
}

const placeholders = (text: string) =>
  [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1] ?? "").sort();

const source = flatten(ARENA_MESSAGES.en_US as Tree);

describe("Arena locales", () => {
  it("covers every upstream locale", () => {
    for (const locale of availableLocales) {
      expect(ARENA_MESSAGES[locale], locale).toBeDefined();
    }
  });

  it.each(Object.keys(ARENA_MESSAGES))(
    "%s has the en_US keys and placeholders",
    (locale) => {
      const messages = flatten(ARENA_MESSAGES[locale] as Tree);
      expect(Object.keys(messages).sort()).toEqual(Object.keys(source).sort());
      for (const [key, text] of Object.entries(source)) {
        const translated = messages[key] ?? "";
        expect(translated.split("|").length, `${locale} ${key}`).toBe(
          text.split("|").length,
        );
        expect(placeholders(translated), `${locale} ${key}`).toEqual(
          placeholders(text),
        );
      }
    },
  );
});

describe("mergeArenaLocale", () => {
  // Upstream replaces a locale's bundle when its load lands; the Arena strings
  // must survive a load that finishes after the switch.
  it.each(["en_US", "en_GB", "de_DE"])(
    "keeps the Arena strings of %s after upstream loads it",
    async (locale) => {
      await Promise.all([loadLocale(locale), mergeArenaLocale(locale)]);

      expect(i18n.global.te("arena.status.serverOnline", locale)).toBe(true);
      expect(i18n.global.te("common.changelog", locale)).toBe(true);
    },
  );
});
