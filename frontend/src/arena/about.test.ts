import { describe, expect, it } from "vitest";
import { ARENA_NOTES_PAGE_URL, parseArenaReleaseNotes } from "./about";

const NOTES = `# Release notes

| Version | Date |
| --- | --- |

## Unreleased

- **Lobby:** something, see [GEMINI.md](../../GEMINI.md#release-notes),
  wrapped onto a second line.

## 0.1.0-dev

2026-12-20 to 21. The first Arena features.

- **Arena:** [\`2d0eb2a\`](https://github.com/rhellxt/romm-arena/commit/2d0eb2a).
`;

describe("parseArenaReleaseNotes", () => {
  const releases = parseArenaReleaseNotes(NOTES);

  it("makes one entry per section, skipping the preamble", () => {
    expect(releases.map((r) => r.tag_name)).toEqual([
      "Unreleased",
      "0.1.0-dev",
    ]);
  });

  it("links each entry to its heading", () => {
    expect(releases[1]?.html_url).toBe(`${ARENA_NOTES_PAGE_URL}#010-dev`);
  });

  it("takes the date from the section's first line", () => {
    expect(releases[0]?.published_at).toBe("");
    expect(releases[1]?.published_at).toBe("2026-12-20T12:00:00");
    expect(releases[1]?.body.startsWith("The first Arena features.")).toBe(
      true,
    );
  });

  it("joins a wrapped list item into one line", () => {
    expect(releases[0]?.body).toContain("#release-notes), wrapped onto");
  });

  it("makes relative links absolute and keeps absolute ones", () => {
    expect(releases[0]?.body).toContain(
      "(https://github.com/rhellxt/romm-arena/blob/main/GEMINI.md#release-notes)",
    );
    expect(releases[1]?.body).toContain(
      "(https://github.com/rhellxt/romm-arena/commit/2d0eb2a)",
    );
  });
});
