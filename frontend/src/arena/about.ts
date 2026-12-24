// The About and Changelog dialogs describe RomM Arena, with RomM credited as its base.
import { storeToRefs } from "pinia";
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { useArenaStore } from "@/arena/store";

// The upstream RomM release this fork is merged from. Change it with every upstream merge.
export const ROMM_BASE_VERSION = "5.5.2";

export const ARENA_REPO = "rhellxt/romm-arena";
const REPO_URL = `https://github.com/${ARENA_REPO}`;
const NOTES_PATH = "docs/arena/release-notes.md";
export const ARENA_NOTES_PAGE_URL = `${REPO_URL}/blob/main/${NOTES_PATH}`;
const NOTES_RAW_URL = `https://raw.githubusercontent.com/${ARENA_REPO}/main/${NOTES_PATH}`;
const NOTES_TIMEOUT_MS = 10_000;

export type AboutLink = {
  icon?: string;
  isotipo?: boolean;
  label: string;
  value: string;
  href: string;
};

export function useArenaAboutLinks() {
  const { t } = useI18n();
  const { config } = storeToRefs(useArenaStore());

  return computed<AboutLink[]>(() => [
    {
      icon: "mdi-gamepad-variant-outline",
      label: t("arena.about.version"),
      value: config.value.arena_version,
      href: ARENA_NOTES_PAGE_URL,
    },
    {
      icon: "mdi-code-braces",
      label: t("common.about-source-code"),
      value: "GitHub",
      href: REPO_URL,
    },
    {
      icon: "mdi-file-document-outline",
      label: t("common.about-documentation"),
      value: "docs/arena",
      href: `${REPO_URL}/tree/main/docs/arena`,
    },
    {
      icon: "mdi-bug-outline",
      label: t("arena.about.issues"),
      value: "GitHub Issues",
      href: `${REPO_URL}/issues`,
    },
    {
      icon: "mdi-monitor-arrow-down",
      label: t("arena.about.desktopApp"),
      value: "RomP Netplay",
      href: "https://github.com/rhellxt/RomP-Netplay",
    },
    {
      isotipo: true,
      label: t("arena.about.basedOn"),
      value: `RomM ${ROMM_BASE_VERSION}`,
      href: `https://github.com/rommapp/romm/releases/tag/${ROMM_BASE_VERSION}`,
    },
  ]);
}

/** The Arena version and its release notes, for the version tag on the sign-in screens. */
export function useArenaVersionDisplay() {
  const { config } = storeToRefs(useArenaStore());
  return {
    version: computed(() => config.value.arena_version),
    href: computed(() => ARENA_NOTES_PAGE_URL),
  };
}

export type ArenaRelease = {
  tag_name: string;
  html_url: string;
  published_at: string;
  body: string;
};

// GitHub's heading anchor: lowercase, punctuation dropped, spaces as dashes.
function anchor(heading: string): string {
  return heading
    .toLowerCase()
    .replace(/[^\w\- ]/g, "")
    .replace(/ /g, "-");
}

// The notes wrap list items at 100 columns, and the markdown preview turns every
// newline into a break: join each indented continuation line to its item.
function unwrap(markdown: string): string {
  return markdown.replace(/\n[ \t]+(?![-*+] |\d+\. )/g, " ");
}

// Relative links in the notes point into the repository; make them absolute.
function absolutizeLinks(markdown: string): string {
  return markdown.replace(
    /\]\((?!https?:|mailto:)([^)\s]+)\)/g,
    (_m, target: string) => `](${new URL(target, ARENA_NOTES_PAGE_URL).href})`,
  );
}

/** Splits the release notes into one entry per `## ` section, newest first. */
export function parseArenaReleaseNotes(markdown: string): ArenaRelease[] {
  return markdown
    .split(/^## /m)
    .slice(1)
    .map((section) => {
      const [heading = "", ...rest] = section.split("\n");
      const tag = heading.trim();
      let body = rest.join("\n").trim();
      // A version section opens with "YYYY-MM-DD[ to DD]. Summary."
      const dated = /^(\d{4}-\d{2}-\d{2})[^.\n]*\.\s*/.exec(body);
      if (dated) body = body.slice(dated[0].length);
      return {
        tag_name: tag,
        html_url: `${ARENA_NOTES_PAGE_URL}#${anchor(tag)}`,
        published_at: dated ? `${dated[1]}T12:00:00` : "",
        body: absolutizeLinks(unwrap(body)),
      };
    })
    .filter((release) => release.tag_name && release.body);
}

export async function fetchArenaReleases(): Promise<ArenaRelease[]> {
  const res = await fetch(NOTES_RAW_URL, {
    signal: AbortSignal.timeout(NOTES_TIMEOUT_MS),
  });
  if (!res.ok) throw new Error(`GitHub ${res.status}`);
  return parseArenaReleaseNotes(await res.text());
}
