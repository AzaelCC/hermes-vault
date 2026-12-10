# Page types: frontmatter and layout

## Rules for every page

- **File names:** lowercase kebab-case, descriptive, `.md`, in the type's folder. Sources often end
  with the platform or kind: `-tiktok`, `-instagram`, `-screenshot`, `-youtube`.
- **Frontmatter** (YAML between `---` lines), in this order:

  ```yaml
  ---
  title: Human Readable Title
  type: source            # project | topic | source | entity | inbox
  created: 2025-01-15     # day the page was made; never changes
  updated: 2025-01-15     # day of the latest change
  tags:
    - travel
    - museums
  sources:
    - "[[sources/some-source.md]]"
  attachments:            # only for pages that keep received files
    - "[[assets/img_example_museum-map.jpg]]"
  ---
  ```

  - On new pages, quote links in frontmatter (`- "[[...]]"`), which is valid YAML. Many older pages
    use them unquoted. When editing a page, keep the style it already uses.
  - Keep any other existing fields you do not recognize.
  - `sources: []` when there are none.
- **Links** use the full vault path, `[[entities/science-museum.md|Science Museum]]`, or `[[sources/x.md]]` when the
  title is not needed. Never link to a page that does not exist. If the target does not deserve a
  page, write the name as plain text.
- **Headings:** `# Title` once, then `##` sections. Leave out empty sections.
- **Attribution:** on an entity or topic page, write a project-specific note with the project
  link ("For [[projects/weekend-trip.md|Weekend Trip]]: …"), so it does not read as a timeless fact.

## source

One page per external item: web page, video, social post, screenshot, document, recording. It
should let the user act months later without reopening the original.

Extra frontmatter, only when known: `url`, `creator`, `source_type` (for example `youtube video`,
`tiktok`, `instagram post`, `screenshot`, `web page`), `published` (the date the source itself
states, never the day you read it), `platform`, `channel`, `duration`. A source page usually has
`sources: []`.

Layout:

```markdown
# Title

One or two lines: what it is, who made it, when and by whom it was shared.

## Summary
Proportional to the source, normally 200–500 words for an article or video, a few lines for a
screenshot. What it argues or shows, and why.

## Key takeaways
- Claims, rules of thumb and decisions it supports, attributed to the source.

## Useful details
- Names, places, addresses, prices, hours, dates, models, commands: copied exactly.

## What is in the images        (screenshots and other images; see images.md)

## Connections
- [[projects/weekend-trip.md|Weekend Trip]]
- [[topics/museum-visits.md|Museum Visits]]
```

## entity

A person, place, venue, organization, product or recurring thing. Create one only when the
threshold in `ingestion.md` is met.

```markdown
## Overview
What or who it is, in two or three lines.

## Details
- **Location:** …
- **Hours / prices / booking:** … (with the source and date when they can change)

## Notes
- For [[projects/weekend-trip.md|Weekend Trip]]: … (project-specific, attributed)

## Sources
- [[sources/….md]]
```

## topic

A lasting subject, interest or preference without a goal, and the user-facing index for lists.

```markdown
# Title

## Overview
What the topic covers, and the user's current focus.

## <Content sections>
Knowledge, preferences, comparisons, developed ideas.

## Watchlist | Wishlist | <list name>
| Title | Type | Status | Priority | Rating | Source | Why saved |
|---|---|---|---|---|---|---|

## Connections
```

List tables: one row per item. Common columns are title, kind, status, priority, `Rating`
(1–10, blank until the user rates the item), source and why it was saved. Each list keeps its own
column set.

- Every row has as many cells as the header. Inside a cell, write `|` as `\|`, including in
  links: `[[entities/tokyo.md\|Tokyo]]`.
- Fill only the cells the user or the source gives. Do not guess a priority or rating.

Editing rules for lists are in `editing.md`.

## project

An effort with an outcome: a trip, a purchase plan, a build. Create or update it whenever the
user's plans need one; they do not have to ask for a project page.

```yaml
review_at: 2025-01-22      # optional next review date if the user wants a review
review_every: monthly      # optional: daily | weekly | biweekly | monthly | quarterly
```

```markdown
# Title

## Status
Phase, the latest important change and its date.

## <Sections that fit the domain>
Add the sections the project needs, such as decisions, options, budget, timeline or next steps.

## Open Questions
- Only unknowns that change scope, order, cost, timing or the next step.

## Decision Log            (optional)
- 2025-01-15: Chose X because Y (who decided).
```

- `## Status` stays near the top and `## Open Questions` near the bottom.
- Keep confirmed decisions apart from tentative options and wishes. Mark what is booked,
  proposed or only considered, with who decided and when.
- Add a dated history entry only when the history will matter later, for example a changed
  decision.
- Bring in project-relevant facts from related sources, and add those sources to `sources:`.
  Do not paste whole source summaries.

## inbox

A capture that cannot be filed without guessing: failed extraction, unreadable file, unclear
content.

```markdown
# Title

## What was received
When, from whom, which file or link, and what the user said with it.

## What failed or is unclear
Exactly what could not be read or decided.

## Attachments
- [[assets/….jpg]]
```

Move its content to the right page once it can be classified, and delete the inbox page in the
same turn.

## Legacy types

- `comparison`, `synthesis`: read and edit existing ones. Put new comparisons and syntheses inside
  the best topic or project.
- `workflow`: retired. Repeatable procedures become Hermes skills. Leave `workflows/` alone.
