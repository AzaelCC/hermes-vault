# Screenshots and other images

Capture small details such as prices, addresses, hours and names exactly.

## 1. Find the image

Hermes stores each image the user sends and names its path in the message:

- `[Image attached at: /path/to/cache/img_example.webp]`,
  when you see the pixels yourself; or
- `[The user sent an image~ Here's what I can see … image_url: /path/to/cache/…]`, when another model
  described it for you.

That cached copy is deleted after about a day, so keep the image in this same turn.

## 2. Keep it

Copy it into `assets/` with the cache id (the `img_…` file name) and a short descriptive slug.
Use the exact source path from the message and the vault path from `vault_info`:

```
cp -n '/path/to/cache/img_example.webp' '/path/to/vault/assets/img_example_cafe-menu.webp'
```

- **Name:** `<cache id>_<descriptive-kebab-slug>.<original extension>`. The id keeps the name unique.
- **Never overwrite** an existing asset (`cp -n`). Check that the copy exists before linking to it.
- **Link it** from the source page, in frontmatter `attachments:` and in the body.

## 3. Describe it

- **Transcribe the specifics exactly:** names, prices with currency, addresses, hours, dates,
  times, ratings, phone numbers, and any other visible text. Keep the original script and add a
  translation if it helps.
- **Separate what is visible from what you infer.** "Shows 12.50 next to 'soup'" is
  visible; "probably the lunch price" is inferred, and must be marked as such.
- **Note what kind of image it is,** such as a TikTok frame, Google Maps card, shop listing,
  chat or ticket, and the app or site if visible. This helps the user find it later.
- **Look again when needed.** If a detail is too small, use `vision_analyze` on the same path
  with a `region` to zoom in, rather than guessing. For dense small print, follow the procedure
  below.

### Dense small print (menus, price sheets, receipts, signs)

- **Crop per section, don't read the page in one pass.** Call `vision_analyze` with `region`
  (`[x1, y1, x2, y2]` in original-image pixels, offset from the crop origin) once per block —
  headings, a column pair, the footer with addresses and hours. Dense two-column layouts lose
  row alignment in a whole-page read, so a price lands on the wrong item or the rows collapse
  into one; the crops are what you transcribe from.
- **Re-read any figure two reads disagree on.** Crop a tight box around name + leader line +
  price and read that alone. Take the value confirmed at that zoom — never an average, never the
  one that fits the pattern of its neighbours (a base pizza can cost more in individual format
  than in the classic size, so "should be cheaper" is not evidence).
- **Bare `$` is not a currency.** Record amounts exactly as printed, then state the presumed
  currency once, based on the venue's city/region, and label it an assumption. Do not convert it
  silently into every line of the page.
- **Keep the printed structure.** Section headings, item order, sizes and weights per row
  (`35cm / 20cm`, `(200g)`, `(6 piezas)`), and the small legend icons (salsa de tomate / sin
  salsa / picante) belong on the page: they are what makes a menu usable months later.
- **A detail on the board is not a fact about the place** unless it is printed there: a branch
  address without a city stays without a city, and opening hours carry the date of the photo.

## 4. File it

1. **Check for duplicates first.** Search for the place, product or title shown.
   - If a page already covers it, update that page with what the screenshot adds: new details,
     plus the image in `attachments:`. Do not create a new source page.
   - If it is a screenshot of an existing source (the same TikTok, article or listing), update
     that source page.
2. **Otherwise create a source page** (`page-types.md`):
   - `source_type: screenshot`, or `image` for a photo.
   - Opening line: who shared it and when, and the user's own words with it.
   - `## What is in the images`, then `## Useful details`.
3. **Connect it.** Link it from the right project or topic, with the useful facts added there and
   attributed to the source. Add the source to that page's `sources:`.
4. **Follow the user's intent.** What they said with the image (want to go, want to buy, remember
   this) decides the status you record. A screenshot alone is interest, not a plan.

## Several images in one message

- Keep their order: Image 1, Image 2…, as sent.
- They are **one source** when they belong together: one post, one listing, one conversation, or
  the same subject. They are **separate sources** when they are about unrelated things. When
  unsure, ask one short question or file them separately.
- Copy every image, including the ones that add nothing new, and list them all in
  `attachments:`.

## Unreadable images

- If part of an image is unreadable, write that on the page ("price cut off", "address
  illegible") and leave the detail out. Never fill it in from memory or general knowledge.
- If you only received a description from another model (the `[The user sent an image~ …]` form),
  say on the page that the details come from an automatic description and may be incomplete, and
  try `vision_analyze` on the path for the specifics.
- If nothing usable can be read, keep the image and create an inbox page (`page-types.md`) that
  says what failed.
