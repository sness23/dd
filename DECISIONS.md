# Decisions log

What we chose, what we considered, why, and when to revisit. Newer
entries appended at the bottom.

## Video source — YouTube-8M

**Chose:** YouTube-8M as the v0 corpus. Comes with precomputed visual
+ audio embeddings, so the SOM input is essentially done. Initial
selection was "YouTube Shorts + yt-dlp" but YT-8M is a strictly
better starting point because of the precomputed features.

**Considered:**
- *TikTok via headless browser.* Closer to the original "TikTok but
  with a map" vibe. Rejected: fragile, ToS-gray, hostile to
  programmatic playback.
- *Your saved/liked TikToks export.* Small, clean. Rejected: corpus
  too small to feel like a map.
- *Mixed personal library of downloaded files.* Pure local. Rejected:
  no discovery surface.

**Revisit when:** YT-8M's link rot or aspect-ratio mix becomes
limiting; or if TikTok ever opens a real API.

## v0 scope — 8M as substrate + your bookmarks pinned

**Chose:** Fit the SOM on a ~10k live YT-8M subset, then drop your
liked / saved YouTube list onto nearest cells. Your stuff is
highlighted; the rest is exploration territory.

**Considered:**
- *8M subset of ~10k, no bookmarks yet.* Simpler. Rejected — the
  bookmark overlay is what makes it personal.
- *Full 8M with a ~1000×1000 SOM.* The "all human knowledge" feeling
  on day one. Deferred — needs tiled rendering, prefetch, real infra.
  Worth doing once the small version proves out.
- *~100 hand-picked videos.* Smallest possible. Rejected — too small
  to exercise the SOM meaningfully.

**Revisit when:** the 10k version feels good and we want to scale to
the real Encyclopedic Palace size.

## Vertical-only constraint — dropped for v0

**Chose:** Use YT-8M videos as-is, horizontal or vertical, full-length
or short.

**Considered:**
- *Use 8M tags + embeddings, source Shorts separately.* Preserves
  the vertical UX but doubles the data pipeline.
- *Filter 8M to vertical / <60s videos.* Cleaner aesthetic. Rejected
  — throws away most of the corpus.
- *Two-layer 8M map + your Shorts pinned on it.* Effectively what we
  did, but constrained to Shorts.

**Revisit when:** the mix of aspect ratios feels jarring once we use
the thing. Add a "Shorts only" filter as a v1 toggle.

## Navigation — snap-swipe to 4 neighbors

**Chose:** Each swipe up/down/left/right jumps to the adjacent SOM
cell. Discrete, TikTok-like, in 2D. Pinch reveals map; pinch back in
resumes playback.

**Considered:**
- *Free 2D pan across the grid.* More map-like, smoother. Deferred —
  harder to make feel good while video is playing under your finger.
  Now planned as `PLAN-mapview.md` v2.
- *Snap-swipe + free pan when zoomed out.* Best-of-both hybrid. Same
  as v2 path.

**Revisit when:** v0 feels too constrained. Free pan is the natural
next step.

## Player — YouTube IFrame API

**Chose:** IFrame API with single recycled player, muted-by-default,
thumbnail-only map view. Predictive prefetch in reserve.

**Considered:**
- *yt-dlp → your CDN → native `<video>`.* Best perf and control.
  Rejected for v0 — ToS-gray, storage cost, infra. Held as the escape
  hatch if IFrame perf is unfixable.
- *Hybrid IFrame for play, yt-dlp for thumbnails.* Likely unneeded —
  YouTube serves thumbnails directly at `i.ytimg.com/vi/{id}/`.
- *Static demo video stub.* Skipped — we want real videos
  immediately.

**Revisit when:** IFrame perf on mobile Safari is the blocker.

## Search — text → embedding → nearest cell

**Chose:** Encode the query with a sentence model client-side, find
the nearest video embedding, fly camera to that cell. Implemented
with `@xenova/transformers` + `Xenova/all-MiniLM-L6-v2` (ONNX),
lazy-loaded from esm.sh on first search.

**Considered:**
- *Text → nearest 8M tag → jump.* Cheaper, aligns with how 8M is
  labeled. Rejected as less rich; possibly add as a fallback.
- *Fuzzy text search over titles / descriptions.* Simplest, no ML.
  Worth adding as a complementary mode.
- *Server-side query encoding.* Wanted to keep the architecture
  static for v0; client-side keeps it deployable to any static host.

**Revisit when:** embedding search results feel poor. A hybrid with
title-text search is likely the answer.

## Persistence — resume where I left off

**Chose:** Last-visited cell saved to `localStorage`. Reopening drops
you back there.

**Considered:**
- *Always start at a home cell.* More exploratory. Rejected —
  conflicts with "deliberate consumption."
- *Breadcrumb history + resume.* Power-user feature. Likely v1.
- *No state.* Skipped — trivial to add, high value.

**Revisit when:** breadcrumb history starts to feel missing.

## Platform — web first, mobile Safari target

**Chose:** Web app designed for mobile Safari. Vanilla HTML/JS/CSS,
no build step, no framework.

**Considered:**
- *Native iOS (Swift / SwiftUI).* Best perf and gesture feel.
  Deferred — iterate faster on web first.
- *React Native / Expo.* Compromise. Rejected — web alone is faster
  to iterate.
- *Web + thin iOS wrapper later.* Likely the v1 path (WKWebView).

**Revisit when:** web hits perf or UX limits we can't solve in mobile
Safari (real background prefetch, offline cache, system gestures).

## Map view — pre-baked atlas image

**Chose:** Server-side, build one 6400×6400 JPEG containing all 10k
thumbnails tiled in the SOM grid. Client draws it once per map open
with a single `drawImage`. See [`PLAN-mapview.md`](./PLAN-mapview.md).

**Considered:**
- *Per-cell `<img>` or `drawImage`.* The v0 smoke-test approach.
  Rejected because it triggers ~300 MB of network, ~10k decodes, and
  ~6 GB of theoretical decoded RGBA — mobile Safari OOMs.
- *WebGL/PixiJS with texture atlas.* Equivalent perf today; CSS
  composite of one `<img>` is already GPU-accelerated. Worth doing
  when we need animated overlays, mipmapped LOD, or >16k cells.
- *Multi-resolution mipmapped atlas (Google Maps slippy tiles).*
  Necessary if we want smooth continuous zoom across LOD levels.
  Deferred until we actually add continuous zoom.

**Revisit when:** atlas exceeds GPU texture limits (>~8192px =
>~16k cells), or we want per-cell animation.

