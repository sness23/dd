# dikdik.me v0 spec

What we built (and what we deliberately set aside for later). The
"chose vs considered" backstory for each decision lives in
[`DECISIONS.md`](./DECISIONS.md); undecided details live in
[`OPEN-QUESTIONS.md`](./OPEN-QUESTIONS.md).

## What it is

A web app, mobile-Safari-first, that plays YouTube videos arranged on
a 2D Self-Organizing Map. Cells are clustered by semantic neighbor —
swiping right moves you to a related video, pinching out shows the
map.

Live: **<https://dikdik.me/web/>** behind basic auth.

## Corpus

- **Substrate:** YouTube-8M video-level features (1024-d visual + 128-d
  audio, mean-pooled per video).
- **Build:** 12 shards from `data.yt8m.org/2/video/train` → 12,124 raw
  records → liveness-filtered → **10,000 final videos** (~86% yield).
- **Per video:** `youtube_id`, `title`, `author`, `tags`,
  audio+visual embedding.
- **Bookmarks:** read-only `data/bookmarks.json` — list of
  `youtube_id`s the map highlights.

## SOM

- 100×100 grid (10,000 cells).
- Fit on L2-normalized video embeddings with minisom (PCA init,
  Gaussian neighborhood), 50,000 iterations.
- Cell assignment: greedy nearest (Hungarian below ~8k; greedy above).
- **All 10,000 cells filled.** Quantization error ~0.99 on cosine
  distance — loose but topology is visibly semantic
  (drums on one row, concerts on another, vehicles on a third).

## Navigation

- **Snap-swipe to 4 neighbors.** Up/down/left/right jumps to the
  adjacent SOM cell. Discrete, TikTok-like, in 2D.
- **`g` (or pinch in) → map view.** Atlas-image render of all 10k
  cells; no per-tile network or decode (see `PLAN-mapview.md`).
- **`g` again (or pinch out) → back to focused cell.**
- **Tap a tile on the map** to jump.
- **Arrow keys** also move the cursor in either view.
- **`?`** opens the keybinding help overlay.

## Search

- **Server-side:** every video's `"{title} | {tags}"` is sentence-
  encoded with `sentence-transformers/all-MiniLM-L6-v2` →
  `data/text_embeddings.bin` (raw float32 N×384, ~15 MB at 10k).
- **Client-side:** on first search, lazy-loads `@xenova/transformers`
  from esm.sh (~25 MB, cached in IndexedDB), runs the matching ONNX
  build of MiniLM in-browser to encode the query, cosine-sims against
  the precomputed embeddings, flies camera to the best cell.

## Persistence

- Last-visited cell saved to `localStorage`. Reopening drops you back
  there.

## Player

- YouTube IFrame API, **single recycled `YT.Player`**.
  `loadVideoById` on each swipe — no iframe respawn cost.
- **Muted by default, autoplay on.** Required for mobile Safari.
- **First touchstart unmutes** the player and hides the audio hint.
- After unmute, taps toggle pause/play (`m` toggles mute).
- Map view pauses; returning to focused resumes.
- Thumbnail at `z:1` as a poster; iframe overlays at `z:2` with
  `opacity: 0` until `onReady` fires; meta at `z:3`. Swipes update
  the thumbnail immediately so no black flash.

## Map view (atlas-backed, since v1 of PLAN-mapview)

- `scripts/09_build_atlas.py` bakes all 10k thumbnails into one 6400×
  6400 JPEG (~13.5 MB) laid out in the SOM grid.
- Client loads the atlas once, draws it once per map open with one
  `drawImage`. Bookmark rings + cursor overlay on top.
- Map-view perf: ~22× less network, ~10,000× fewer decodes, single
  composite per frame.

## Bookmarks

- File-based (`data/bookmarks.json` — `{"ids": [...]}`); read-only.
- Focused view: gold ★ top-right if current cell is bookmarked.
- Map view: gold border ring around each bookmarked cell.
- Adding via the UI is deferred; YouTube Takeout → bookmarks.json
  importer is deferred.

## Client + hosting

- Vanilla HTML/JS/CSS, no build step.
- Served by nginx on an EC2 instance behind an ALB that terminates
  HTTPS, with a login in front.

## Out of scope for v0 → v1

Tracked in [`ROADMAP.md`](./ROADMAP.md) and
[`OPEN-QUESTIONS.md`](./OPEN-QUESTIONS.md). Highlights:

- Continuous pan/zoom (replacing snap-swipe + discrete map mode).
- Multi-video cells / clusters.
- YouTube Takeout import → bookmarks.
- Adding/removing bookmarks from the UI.
- Native iOS wrapper.
- TikTok ingestion.
- WebGL for >16k cells / animated overlays / mipmapped LOD.
