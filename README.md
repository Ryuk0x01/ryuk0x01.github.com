# ryuk0x01 — Portfolio

A standalone, static portfolio for **Soufiane Hachimi (ryuk0x01)** — security researcher, CTF player, and Computer Science & Software Engineering student.

Monochrome editorial design: near-black canvas, off-white type, hairline rules, oversized serif headlines, and one inverted paper-white section for selected work. No build step, no runtime dependencies.

## Preview

```bash
# from the project root
python3 -m http.server 8099
# then visit http://localhost:8099
```

Opening `index.html` directly also works, with two caveats: `file://` blocks `localStorage`, so the theme choice will not persist, and the write-up pages should be reached through their folders (`writeups/<slug>/`) rather than raw files.

## What's here

**Home** (`index.html`) — hero, about, expertise, inverted selected-work band (six GitHub projects), write-up preview, Medium band, contact.

**Write-ups** — `writeups/index.html` is the archive; each entry opens a full article at `writeups/<slug>/index.html` with metadata, tags, table of contents, reading progress and syntax-highlighted code.

**404** (`404.html`) — matching empty-state page with routes back into the site.

## Features

- **Light / dark theme** — toggle in the nav, persisted in `localStorage` (`ryuk0x01-theme`). An inline script in `<head>` applies the stored (or system) theme before first paint, so there is no flash. `?theme=light` / `?theme=dark` overrides for one page load without saving. `<meta name="theme-color">` tracks the active theme.
- **Command palette** — `⌘K` / `Ctrl+K` (or the nav search button) opens a filterable list of sections, pages, write-ups, projects and social links. Arrow keys navigate, `↵` opens, `Esc` closes. It is injected by `script.js` and is root-aware, so it works from `/writeups/` subpages too.
- **Reading progress + TOC scrollspy** — a 2px progress rule follows the article body; the table of contents highlights the section you are reading, including headings that are not listed in the TOC.
- **Copy buttons** — one tap per code block, with a clipboard fallback for non-secure contexts. The email address has its own copy control.
- **Accessibility & motion** — skip link, keyboard-operable menu and palette, visible focus states, `aria-expanded` / `aria-pressed` / `aria-current` wired up, and every animation disabled under `prefers-reduced-motion`.
- **Print styles** — article pages print cleanly without nav, TOC or copy chrome.

## Structure

```
portfolio/
├── index.html                       # home page
├── 404.html                         # not-found page
├── styles.css                       # design system, layout, article prose, responsive + print rules
├── script.js                        # theme, command palette, nav, reveals, progress, scrollspy, copy
├── tools/
│   └── build_writeups.py            # Markdown → article HTML generator (build-time only)
├── writeups/
│   ├── index.html                   # write-up archive (/writeups/)
│   ├── *.md                         # source write-ups
│   ├── halloween-store/index.html   # generated article pages
│   ├── idor-methodology/index.html
│   └── leaky-jar/index.html
└── assets/
    ├── favicon.svg
    └── images/                      # avatar
```

Article pages are generated from the Markdown files (front-matter title/description/tags, tables, code blocks, callouts and simple math). The generated HTML is committed, so the site still works with no build step — re-run the converter only when a write-up changes.

Images are emitted with intrinsic `width`/`height` (looked up in `IMAGE_DIMENSIONS`) plus `loading="lazy"`, so the browser reserves the correct aspect ratio before the screenshot arrives and the page does not shift as it loads. Add a new screenshot's asset id and natural size to that map when you add one to an article.

## Design notes

- **Type:** Instrument Serif (display), Inter (body), JetBrains Mono (labels and metadata) — loaded from Google Fonts with a local system fallback.
- **Palette:** dark theme is `#080808` background with `#f2f2ee` foreground; light theme is warm paper `#f4f4ef` with near-black ink. No accent colours. The selected-work band inverts against the page in both themes, and code blocks stay dark (monokai) in both so highlighting keeps its contrast.
- **Motion:** scroll reveals, hover inversions and nav scrollspy — all disabled under `prefers-reduced-motion`.

## Editing

- Text and links live in `index.html`; archive copy is in `writeups/index.html`.
- Colours, spacing and typography are CSS custom properties at the top of `styles.css`. Theme-specific values live under `[data-theme="light"]`.
- Write-up sources live in `writeups/*.md`. After editing one, regenerate its page:

  ```bash
  python3 tools/build_writeups.py
  ```

  Then add a matching entry to `writeups/index.html`, the home-page preview, and the palette list in `script.js` if it is a new write-up.
- When adding a page, include the inline theme script in `<head>`, the `#themeColor` meta tag, the nav tools block, and set `data-root` on `<body>` (`""` at the root, `"../"` one level down) so the palette links resolve correctly.

## Deploy

**GitHub Pages (subpath):** push the repo and point Pages at the branch. The site will live at `https://ryuk0x01.github.io/portfolio/` — all asset paths are relative, so it works as-is.

**Custom domain / root:** copy the contents of `portfolio/` to the root of the publishing branch (or a dedicated repo) and serve it directly.

One tweak after picking a URL: make `og:image` in `index.html` absolute (e.g. `https://ryuk0x01.github.io/portfolio/assets/images/avatar.webp`), since social scrapers ignore relative paths.

## Credits

Designed & built by Soufiane Hachimi.
