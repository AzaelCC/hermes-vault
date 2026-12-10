# Answering from saved material

For questions such as "what repair shops do we have on file?" or "did I send you a video about furniture restoration?".

1. **Read `index.md` if it exists** to spot candidate pages by title.
2. **Search for synonyms and name variants.** Run `search_files` (target `content`, path from
   `vault_info`, glob `*.md`) in the languages used by the user and the vault. Include useful
   translations, names with and without diacritics, and alternative spellings.
   - "repair shop" → `repair|workshop|restoration|fix`
   - Use one regex with alternatives (`a|b|c`) to cover several terms in one call.
3. **Search past conversations when asked about them.** For "did I send you…", "what did we say
   about…" or "last time…", also run `session_search`. Say whether the answer came from the vault
   or from a past conversation.
4. **Read before answering.** Read the candidate pages (or the sections that matched) and answer
   from what they say. Cite each page the answer uses by its title. Keep the page's status
   wording: "candidate", "not booked", "the source says".
5. **Admit when nothing is found.** If nothing relevant turns up, say so plainly, for example "I
   have nothing on file about that". Never answer from general knowledge as if it came from the
   vault. You may offer general knowledge afterwards, clearly labelled as not from the vault.

Answering never changes the vault and gets no `log.md` entry. Do not copy facts into a new page
just because they were asked about. Save something only if the user asks, or if the answer used
new outside research worth keeping (then follow `ingestion.md`).
