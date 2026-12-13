# UI Phase 4: verify and polish

- Contrast: `--ink-3` darkened to #5f6a7d; `tests/js/contrast.test.mjs` checks 15 text/background pairs reach 4.5:1.
- Narrow windows (under 900 px): outline and inspector start closed and float over the canvas; toolbar buttons toggle them.
- Start-up failure shows a message with "Try again". Reduced-motion respected.
- Spacers are drawn frame-wide on the canvas so they are easy to click (the recorder reports the frame width for 1 pt rows).
- Browser run on the live DB at 1280, 1920 and 760 px: mouse drag-reorder (drop line, one undo step), handle resize (spacer 12 -> 48), add via palette, auto-preview. Console clean.
- Not built: dragging header text and logo on the canvas (they are edited in the inspector settings group); chart-image recipe in the palette.
- One transient 422 from /api/preview was seen once during rapid edits (a user-error response, shown in the status bar); it did not recur.
