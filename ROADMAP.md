# Roadmap

Phased plan. Each phase shipped on its own. Marked done where actually
deployed.

## Phase 0 — data pipeline ✅

- ✅ Pull YT-8M video-level features (1024-d visual + 128-d audio,
  mean-pooled per video).
- ✅ Liveness filter via YouTube oEmbed.
- ✅ Pick a v0 subset.
- ✅ Output: per-video records + aligned `embeddings_final.npy`.

Actual yield: 12 shards → 12,124 raw → 10,000 final (~86%).

## Phase 1 — SOM training ✅

- ✅ Fit 100×100 SOM via minisom (PCA init, Gaussian neighborhood,
  50k iters).
- ✅ Cell assignment: greedy nearest above 8k, Hungarian below.
- ✅ Persist as `som.json`.

10,000/10,000 cells filled. Quantization error ~0.99 — loose but
topology is visibly semantic.

## Phase 2 — static prototype ✅

- ✅ Web app: 100×100 grid, snap-swipe between cells, pinch to see
  map.
- ✅ `localStorage` for last-visited cell.
- ✅ Mobile Safari tested on a real phone.

## Phase 3 — real playback ✅

- ✅ YouTube IFrame API, single recycled `YT.Player`.
- ✅ Mute-by-default; unmute on first interaction.
- ✅ Pause on map view; resume on return.
- ✅ Tap-to-pause/play; `m` to toggle mute.

Predictive prefetch held in reserve — not yet needed.

## Phase 4 — bookmarks overlay ✅

- ✅ File-based `data/bookmarks.json`.
- ✅ Gold ★ on focused view; gold ring on map view.
- ❌ YouTube Takeout importer (deferred — manual list works).
- ❌ Add/remove from UI (deferred).

## Phase 5 — search ✅

- ✅ Server-side text-encoding pipeline (`08_embed_text.py`) using
  `sentence-transformers/all-MiniLM-L6-v2`.
- ✅ Browser-side query encoding via `@xenova/transformers` (lazy-
  loaded from esm.sh, IndexedDB-cached).
- ✅ Cosine-sim nearest-neighbor → fly camera to that cell.

## Phase 6 — production hosting ✅

(Originally called "polish" — superseded by deployment work.)

- ✅ Deployed to nginx over HTTPS.
- ✅ Login in front of the site.
- ✅ Help overlay (`?` key).
- ✅ Atlas-backed map view (see `PLAN-mapview.md` v1).
- ❌ Cluster labels per region (deferred, see Phase 6.5).
- ❌ Watch-history heatmap (deferred).
- ❌ Breadcrumb history (deferred).

## Held in reserve (perf escape hatches)

For the YouTube IFrame, in order, if mobile perf is unacceptable:

1. Single recycled player — ✅ already in Phase 3.
2. Thumbnail-only map view — ✅ in Phase 2.
3. Atlas-backed map view — ✅ in Phase 6 (`PLAN-mapview.md` v1).
4. Predictive prefetch — not yet needed.
5. Fallback: yt-dlp → own CDN → native `<video>`. ToS-gray, held in
   reserve.

For the map view, in order:

1. ✅ Atlas image (Phase 6).
2. Continuous pan/zoom via CSS transform — see `PLAN-mapview.md` v2.
3. WebGL/PixiJS — see `PLAN-mapview.md` v3, only if a specific
   trigger fires (>~16k cells, animated overlays, true mipmapped LOD).

## What's next (post v0)

In rough priority order; revisit after we've actually used the deploy:

### Continuous pan/zoom (`PLAN-mapview.md` v2)

Replace the discrete focused/map switch with one pannable, zoomable
view. Atlas as background `<img>` with `transform: translate scale`;
swap in `hqdefault.jpg` overlay when zoomed past a threshold. Half a
day; closes the gap to the original brief ("pinch in and out and it
will show you the map around where you are").

### YouTube Takeout import

Turn a Takeout `watch-later.csv` / `liked-videos.csv` into
`data/bookmarks.json`. Probably ~50 lines of Python. Then ten minutes
later you've got a personal layer on top of the 8M substrate.

### Phase 6.5 — visual polish for the map

- Cluster labels (top tag per region) at zoom-out.
- Watch-history heatmap as a toggleable overlay (requires tracking
  visited cells in localStorage — easy add).
- Smooth swipe animations.
- Dead-cell handling (skip on swipe; nothing yet — but rare so far).

### Scale up

The current corpus is 10k. The original brief is "all the works of
man." Realistic increments:

- 30k–50k videos by downloading more YT-8M shards (cheap; same
  pipeline).
- Re-embed corpus with CLIP for better topology + cross-modal search
  (one-time compute, big quality jump).
- WebGL atlas once we cross ~16k cells (single-image atlas hits GPU
  texture limits).

### Native iOS wrapper

WKWebView shell around the web client — gives us offline cache,
background prefetch, system-level pinch/swipe gestures. Defer until
the web client hits its UX ceiling.

### TikTok ingestion

If/when TikTok opens an API, or via a headless-browser scrape.
Currently the LICENSE landscape is hostile.
