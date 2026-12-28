# Mossline Tea Bar — Drink menu

A one-page drink menu for **Mossline**, built as a single self-contained
`index.html` (no framework, no build step) and deployed directly to GitHub
Pages. The studio assistant (`chat.html`) is unchanged.

## The idea

The drink word — **MATCHA**, **HOJICHA**, **YUZU** — is set huge in League
Gothic across the screen and split into two halves. The glass photo stands
in the gap. Switching drinks slides the letters out and in with a stagger
and blur, the glass slides and tilts sideways, and the background and accent
colours transition through CSS custom properties.

- Switch with the round side arrows, keyboard arrows, pointer swipe, or the
  dot + word tabs under the info row.
- Below the glass: the drink name with a small temperature pill, the
  description, the price and a **Make it yours** button.
- Header: only the centred wordmark. No counters, no footer strip.

## Drinks

| Drink | Tag | Price | Background | Accent |
| ----- | --- | ----- | ---------- | ------ |
| Iced Matcha | ICED | €5.40 | `#E9EADB` | `#4F6B2A` |
| Hojicha Latte | HOT | €4.80 | `#EFE5DA` | `#7B4A2A` |
| Yuzu Sencha Tonic | SPARKLING | €5.10 | `#F2EBD3` | `#C9961E` |

Prices are sample content. Edit the `DRINKS` array at the top of the script
in `index.html` to change names, prices, descriptions or colours.

## Condensation

Iced drinks get a Canvas 2D condensation layer over the photo, masked to the
photo alpha with `destination-in`:

- a faint milky frost film with micro specks under a fog mask;
- small beads drawn as lenses (a flipped, magnified crop of the photo inside
  each bead, a soft shadow, a darker rim, a light glint and a highlight);
- a few larger drops at a time wait, then slide down in stick-slip segments,
  absorb the beads they touch, erase a clear trail in the fog that slowly
  fogs over again, and leave tiny beads behind;
- drops that reach the bottom grow a wet band at the glass base and a soft
  puddle under the glass, which slowly evaporate.

The hot drink has no condensation. The effect pauses while the order dialog
is open, when the tab is hidden, and under `prefers-reduced-motion` (which
draws a static frost instead).

## Order dialog (demo checkout)

A native `<dialog>` with three steps:

1. **Make it yours** — drink photo and price on the drink colour, extras as
   checkbox rows (Extra shot +€0.60, Vanilla +€0.40, Cold foam +€0.70),
   sweetness as a segmented radio (None, Light, Regular, Sweet), a quantity
   stepper and a **Review order** button with the live total.
2. **Your order** — summary lines and total, **Back to extras**, and a **Pay**
   button with the note “Demo checkout. No payment is taken.”
3. **Receipt printer** — left: a tilted PAID stamp, “Payment received”, the
   amount and **Back to the menu**; right: a printer body with vents, a green
   glowing LCD, PRINT / TEAR / DONE lights and a large orange ENTER key.
   ENTER prints the receipt (paper rises over about 3 s while the LCD fills a
   12-cell progress bar), then shows READY / TEAR HERE; a second press tears
   it and the LCD shows DONE / THANKS. Reduced motion skips straight to the
   printed state.

## Photos — swapping in your own

The current photos in `assets/drinks/` are **generated placeholders**. To use
your own pictures:

1. Export each drink as a **2:3** image, transparent PNG/WebP preferred
   (transparent backgrounds make the condensation mask follow the glass).
2. Save them as `assets/drinks/matcha.webp`, `hojicha.webp` and `yuzu.webp`
   (keep the filenames — the code and `assets.json` reference them).
3. Update the `sha256` and `bytes` values in `assets.json` for the new files
   (or just delete those entries — the site does not read `assets.json` at
   runtime).

## Pages & checks

- `index.html` — the drink menu (inline CSS/JS, Google Fonts: League Gothic
  for the giant word and headings, Figtree for everything else).
- `chat.html` — the studio assistant, unchanged.
- `npm run test:static` — validates local assets, anchors, labels and
  structured data, and syntax-checks the JS files.
- `npm test` — static checks plus the Playwright suite in `tests/`
  (menu switching, order flow, layouts, chat, WCAG AA audits, no-JS
  readability). The browser tests need `npx playwright install chromium`
  once; they are skipped automatically where the browser cannot be
  downloaded.

## Accessibility

Semantic landmarks and headings, labelled controls, visible focus,
`aria-current` tabs, a live LCD status, native dialog focus handling, and
`prefers-reduced-motion` support throughout. Content remains readable without
JavaScript via the `<noscript>` drink list.
