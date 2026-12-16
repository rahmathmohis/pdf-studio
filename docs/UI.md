# PDF Studio UI

Vanilla ES modules, no build step, no network assets. Served from `src/pdfreport/designer/static/`.

## Structure

- `index.html` loads the CSS files (tokens, base, shell, overlays, one per view, studio, canvas) and `js/app.js`.
- `js/app.js` boots the shell, the router and global shortcuts (Ctrl+K palette, Ctrl+/ help).
- `js/core/` router (hash routes, lazy views, `canLeave` guards), `data.js` (cached `/api/home` store), `api.js`, `format.js`, `thumbs.js`, `keys.js`.
- `js/shell/` nav, top bar, connection pill, command palette, search ranking.
- `js/ui/` shared parts: `dom.js` (`h`, `fill`), `icons.js` (inline SVG sprite), `dialog.js`, `menu.js`, `toast.js`, `kit.js`.
- `js/views/` one file group per view: templates, template-detail, studio, generate, validate, data, assets.
- `js/panels/` and `js/canvas/` the Studio page editor.
- Tests: `node --test tests/js/*.test.mjs`.

## Design tokens (`css/tokens.css`)

Nav ink `#0f1b2d`, one accent blue `#2563eb` (text use `--accent-ink`), cool greys, 4px spacing grid, radii 6/8/12, layered shadows, system font stack, tabular numbers. Contrast pairs are checked by `tests/js/contrast.test.mjs`, which reads the `--name: #hex` tokens.

## Adding a view

1. Create `js/views/<name>.js` exporting `mount(el, ctx)` that returns `{ unmount, canLeave?, update? }`.
2. Add the route to `ROUTES` in `js/core/router.js` and a loader in `LOADERS` in `js/app.js`.
3. Add a nav item in `js/shell/shell.js` and a `css/<name>.css` link in `index.html`.
4. Build DOM with `h()` and `fill()`; never put data into innerHTML.
