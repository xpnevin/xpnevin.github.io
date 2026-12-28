# NEVIN — studio site

The single-page studio of **Nevin Manoj**: video editing, videography and
photography. An independent, image-led site deployed straight to GitHub Pages.
**No build step, framework or runtime packages** — just static HTML, inline
CSS/JS and self-contained fonts.

The look is inspired by the *Mossline* drink-menu composition: a giant split
word, a photo set into the gap, soft slide/tilt motion and a calm colour shift
between sections — here restyled for three creative services instead of drinks.

## Structure

`index.html` is one self-contained file:

- **Giant split word** — `CUT` / `REEL` / `STILL` — with the service photo
  seated in the gap. Stagger/blur slide on change.
- **Photo** (`#glassImg`) slides and tilts in on each switch, masked to its
  shape.
- **Ambient light field** — a drifting accent-tinted canvas over the photo
  (paused for reduced motion, hidden tabs and the open dialog).
- **Info row** — service name, a category pill (EDIT / FILM / SHOT),
  description, an `ENQUIRE` marker and a **Make it yours** button.
- **Controls** — arrows, left/right arrow keys, swipe and the word tabs.
- **Brief dialog** — a three-step enquiry (what you need → style & quantity →
  summary) that "prints" a brief ticket on a little receipt printer. It is a
  demo: **nothing is sent.**
- **Mobile (≤760px)** — smaller word and photo, hidden arrows, full-width
  dialog, stacked receipt.
- **No-JS fallback** — a `<noscript>` list of the three services.

Each service drives CSS variables (`--bg`, `--accent`, `--on-accent`) so the
whole page eases between palettes as you move through them.

## Pages

| File         | Purpose                                                       |
| ------------ | ------------------------------------------------------------ |
| `index.html` | The studio menu of three services.                           |
| `chat.html`  | A small studio assistant (keeps its own design system).      |

## Local check

```
npm run test:static      # validates pages, assets, anchors and structured data
npx playwright test      # interaction + a11y tests (needs a browser binary)
python3 -m http.server 4173   # preview at http://127.0.0.1:4173/
```

## Swapping in your own photos

The three placeholder photos live in `assets/work/`:

| Service       | File                  |
| ------------- | --------------------- |
| Video editing | `assets/work/edit.webp` |
| Videography   | `assets/work/reel.webp` |
| Photography   | `assets/work/still.webp` |

Replace each file with your own image at roughly a **2:3 portrait** (the glass
is `aspect-ratio: 2 / 3`; a square or portrait will be cropped with
`object-fit: cover`). Keep the same filenames so nothing else needs to change.
Alt text and the service copy live in the `SERVICES` array near the top of the
`<script>` in `index.html`.
