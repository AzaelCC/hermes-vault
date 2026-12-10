# Changing projects and lists

For requests such as "move Science museum to Thursday", "we booked the river cruise", "add this
film to the watchlist, rated 8" or "remove the jacket from the wishlist".

## Rules

1. **Read the page first.** Read the whole page, or at least every section the change touches.
   Find every place the item appears: a day, the activity pools, the next-work list and the open
   questions can all mention it.
2. **Edit with `patch`, never `write_file`.** Keep each `old_string` as small as possible while
   still unique on the page. Day sections repeat near-identical lines ("Keep the evening light"),
   so include the nearest heading or a neighbouring line when that is what makes it unique.
   `write_file` is for new pages only.
3. **A move is one edit.** Removing text in one place and adding it in another happens in a single
   V4A `patch` call (below), so a half-done move never lands. The same goes for any change that
   must touch several places at once, such as a day swap, or a decision that changes both the day
   and the open questions.
4. **Check the result.** Re-read the changed sections after the edit. Confirm the text is where
   it should be, nothing else moved, and the item no longer appears where it was.
5. **Keep the project layout.** `## Status` stays near the top and `## Open Questions` near the
   bottom. Keep confirmed decisions apart from tentative options, and note who decided what and
   when: "Booked (user, 2025-01-15)". When an option becomes a decision, update its wording in
   place ("Candidate only" → "Booked"). Also remove the open question or next-work item it
   answers, in the same `patch`.
6. **Resolve relative days from the page.** Work out "Thursday" or "the second day of the trip" from the
   page's own dates, and say which date you used in the reply. If it is ambiguous, ask.

## The V4A form of `patch`

Call `patch` with only a `patch` argument (no `path`, `old_string` or `new_string`). The body:

```
*** Begin Patch
*** Update File: /path/to/vault/projects/weekend-trip.md
@@ #### Day 1 - Saturday @@
 - Check in to the hotel.
-- **Science museum:** reserve timed tickets.
@@ #### Day 2 - Sunday @@
 - Have breakfast near the station.
+- **Science museum:** reserve timed tickets.
*** End Patch
```

- **One prefix character on every line,** followed by the page line exactly as it is:
  - a space for context (unchanged);
  - `-` for a removed line;
  - `+` for an added line.

  Markdown bullets start with `-`, so a kept bullet is ` - …`, a removed bullet is `-- …`, and an
  added bullet is `+- …`.
- **`@@ … @@`** carries a hint, usually the nearest heading. It places the hunk when its text
  appears more than once.
- **Every hunk needs at least one context or removed line.** A hunk of only `+` lines is placed
  after the hint line, or at the end of the file if the hint is not found.
- **Copy context and removed lines exactly** from what `read_file` showed, without the
  `NUMBER|` prefix. Matching is forgiving: a line that is only close is still found, and is then
  replaced by your version of it. A mistyped context line therefore silently rewrites a line of
  the page.
- **Hunks apply in order, and the file is written once.** If a hunk cannot be located at all,
  nothing is written: re-read the page and retry.

## Checking the diff

`patch` returns a unified diff, the same for both forms. Read it before doing anything else:

- Every `-`/`+` line must be one you meant to change. A `-`/`+` pair on a line you only gave as
  context means it was rewritten. Restore it right away with another `patch`, using the original
  text from your earlier `read_file`.
- A note that says **"Non-exact match"** means the text was located approximately. Re-read the
  changed sections and confirm nothing next to them was duplicated or dropped.
- Use the absolute path, and one `*** Update File:` per page. A change across several pages
  (a project plus a list) can go in one patch with one `Update File` block each.

## Lists

Lists, such as `topics/media-watchlist.md`, `topics/shopping-wishlist.md` and
`topics/ai-model-watchlist.md`, are Markdown tables with one row per item.

- **Operations:**
  - **Add:** a new row, after the last row or in the order the list uses.
  - **Remove:** delete the row.
  - **Rate:** fill the `Rating` cell, 1–10.
  - **Change status:** for example `watchlist` → `watched`, or `interested` → `bought`.
  - **List:** read the page and answer.
- **One row at a time.** The `old_string` is the whole row (or the row plus its neighbour when
  adding). Never rewrite the whole table to change one row.
- **Keep the table valid:** every row has the same number of cells as the header. Escape `|` inside
  a cell as `\|`, which includes wiki links with a title: `[[sources/x.md\|Title]]`. Use `—` for an
  empty source and leave `Rating` blank until the user rates the item.
- **Fill only the cells the user or the source gives.** Leave the others blank, or `unspecified`
  where the list already uses that. Never guess a priority or a rating.
- **`Rating`** is a 1–10 number, blank until the user gives one. "Add this film, rated 8" fills it
  when adding the row. If a list has no `Rating` column yet, add the column in one patch that
  changes the header, the separator and every row.
- **A new field** the user starts using (for example "where to watch") becomes a new column on that
  list, added the same way. It never becomes free text in another cell.
- **Each item keeps** its source page link when there is one, and its "why saved".
- **Listing is a read:** no edit and no `log.md` entry. Adding, removing, rating and status changes
  are edits and get one `log.md` entry for the turn.
- `topics/travel-bucket-list.md` is a list of nested bullets, one block per place, not a table.
  Keep that form. Add, remove and change one place's block at a time. A rating goes in a
  `**Rating:**` bullet (1–10) inside that place's block, added when the user first rates it.
