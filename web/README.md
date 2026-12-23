# dikdik.me web client (Phase 2)

Vanilla HTML / JS / CSS. No build step, no framework. Reads
`../data/som.json` (the output of Phase 1) and lets you swipe between
SOM cells. Thumbnails only — no video playback yet.

## Run locally

Serve from the **project root** (so `web/` and `data/` are siblings):

```bash
python3 -m http.server 8765
```

Then open: <http://localhost:8765/web/>

## Run on a real phone (same Wi-Fi)

```bash
python3 -m http.server 8765 --bind 0.0.0.0
```

Then on the phone, open `http://<your-laptop-ip>:8765/web/`.

If iOS Safari refuses to load the page, your laptop's firewall is
probably blocking port 8765 — check before debugging the app itself.

## Controls

| Action            | Effect                                |
|-------------------|---------------------------------------|
| swipe up/down     | move to cell south / north            |
| swipe left/right  | move to cell east / west              |
| pinch in          | open map view                         |
| pinch out         | back to focused cell                  |
| tap on cell       | toggle pause / play                   |
| tap on map        | jump to that cell                     |
| tap **search** pill | open the search bar                 |
| first interaction | unmutes the player (mobile autoplay)  |
| arrow keys        | move cell (both views, desktop)       |
| space             | toggle pause / play (desktop)         |
| `/`               | open search (desktop)                 |
| `g`               | toggle map view (desktop)             |
| `m`               | toggle mute (desktop)                 |
| `Esc`             | close search / leave map (desktop)    |
| `u`               | force unmute (desktop)                |

## Bookmarks (Phase 4)

`../data/bookmarks.json` (read-only for v0):

```json
{ "ids": ["youtube_id_1", "youtube_id_2", ...] }
```

- In **focused** view, bookmarked cells show a gold ★ in the top-right.
- In **map** view, bookmarked cells get a gold border ring.
- File is loaded once at boot; reload the page after editing.

Adding / removing bookmarks from the UI is deferred. Takeout import
(turning a YouTube Takeout `watch-later.csv` into `bookmarks.json`)
is also deferred.

## Search (Phase 5)

Typing a query opens the map's nearest semantic neighbor.

- Pipeline: server-side `scripts/08_embed_text.py` encodes every
  video's `"{title} | {tags}"` with `sentence-transformers/all-MiniLM-L6-v2`
  → `data/text_embeddings.bin` (raw float32 N×384) + `.json` metadata.
- Browser: on first search, lazy-loads `@xenova/transformers` from
  esm.sh (~25 MB, cached via IndexedDB), runs the matching ONNX
  build of MiniLM in-browser to encode the query, takes the
  highest cosine sim, flies camera to that cell.
- Verified: "guitar" → Blues Guitar (0.64), "cartoon animation"
  → Dragon Ball Z (0.65), "football game" → the football academy
  clip via tag-driven match.

The first search after a cold page load takes a few seconds (model
fetch + warmup). Subsequent searches are instant.

Position is saved to `localStorage`; reopening drops you back where
you were.

## Files

- `index.html` — root markup, viewport meta.
- `styles.css` — full-viewport dark layout.
- `app.js` — loads `som.json`, renders, handles gestures.

## Playback (Phase 3)

A single recycled `YT.Player` lives inside `#player`. On each swipe we
call `player.loadVideoById(...)` rather than spawning a new iframe —
that's the main perf trick for mobile.

- **Autoplay + mute by default.** Required by mobile Safari; the iframe
  starts muted so it autoplays.
- **First user gesture unmutes.** Any swipe or tap unmutes the player
  for the rest of the session. After that, taps toggle pause/play.
- **Map view pauses; returning to focused resumes.** The iframe stays
  alive — only paused — so flipping in/out of the map is cheap.
- **Thumbnail underneath as a poster.** The `<img id="thumb">` sits at
  z-index 1; the iframe overlays at z-index 2 with `opacity: 0` until
  `onReady` fires, then fades in. Swipes always update the thumbnail
  immediately so there's never a black flash.

## What's mocked / missing (intentional)

- **No prefetch beyond thumbnails.** Predictive second-player warm-up
  (a hidden YT.Player on the most-likely-next cell) is held in reserve
  for if swipe latency is bad on a real phone.
- **Map view is a single canvas drawn once per show.** Fine for the
  smoke-test 7×7. For a real 100×100 map (10k tiles) we'll likely need
  viewport-clipped redraw or LOD.
- **No bookmarks overlay.** Phase 4.
- **No search.** Phase 5.

## Adding your own SOM

The app reads whatever `../data/som.json` produces. To test with the
real ~10k corpus, run Phases 0 and 1 (see `../scripts/README.md`),
then reload the page.
