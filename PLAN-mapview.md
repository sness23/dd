# Map-view performance plan

The first production deploy (10,000-video, 100×100 SOM) revealed major
perf problems in the map view. The smoke-test approach (one `<img>`-via-
`drawImage` per cell, lazy fetched) does not scale to 10k tiles on
mobile. This doc records the diagnosis and the phased plan.

## Root-cause: four bottlenecks, all simultaneously

1. **Network: ~300 MB of thumbnails.** `hqdefault.jpg` is ~30 KB × 10k.
   Cold cache on LTE = minutes.
2. **Decode: 10k JPEG decodes.** Even cached, mobile Safari evicts
   decoded bitmaps aggressively and re-decodes on demand.
3. **Memory: 6+ GB theoretical decoded RGBA.** 10k × 480×360×4 bytes ≈
   6.6 GB. Mobile Safari OOMs / evicts long before this. The "everything
   goes blank" failure mode.
4. **Render: 10k `drawImage` calls per redraw.** ~50–200 ms on mobile —
   perceptible jank, but the smallest of the four.

**Memory is the killer.** Faster rendering wouldn't fix the underlying
"the browser can't hold this much" problem.

## The fix: one pre-baked atlas image

Server-side, build **a single image** containing all 10k thumbnails at
small size (64×64 per cell), laid out in the SOM grid. Map view renders
that one image scaled to fit.

- 100×100 × 64×64 = **6400×6400 atlas**, JPEG ~5 MB
- 1 HTTP request, 1 decode, ~160 MB peak decoded RGBA
- Pan/zoom via CSS `transform: scale()` — GPU-accelerated for free
- Cursor + bookmark rings stay as a small canvas overlay

This collapses all four bottlenecks at once: ~60× less network, ~10000×
less decode, ~40× less memory, single composite per frame.

## Why WebGL probably isn't needed yet

WebGL's wins solve problems we don't currently have:

| WebGL gives us            | We get it without WebGL because…                       |
|---------------------------|--------------------------------------------------------|
| GPU-accel transform       | CSS `transform: scale()` is GPU-accel already          |
| Few draw calls            | One atlas image = one draw call                        |
| Texture in GPU memory     | `<img>` becomes a compositor texture automatically     |

WebGL **does** start paying off when:

1. **Continuous pan/zoom with LOD** — multi-resolution atlas mipmapping
   with smooth fades between levels
2. **Animated per-cell effects** — bookmarks pulsing, search-hit cells
   glowing, watch-history heatmap, particle effects
3. **>~50k cells** — single atlas exceeds GPU texture limits
   (4096×4096 or 8192×8192 on most mobile GPUs)
4. **In-browser compute** (WebGPU class — tweaking the SOM live)

None of those are v1 problems. They're all in scope for the Encyclopedic
Palace endgame, where we'll absolutely want WebGL or WebGPU.

## Phased path

### v1 — static atlas (1 day, fixes the immediate problem)

Goal: the existing 10k-video deploy actually works on a phone.

1. `scripts/09_build_atlas.py`
   - For each of 10k videos, fetch `mqdefault.jpg` concurrently.
   - Center-crop to square, resize to 64×64.
   - Paste into a 6400×6400 RGB canvas at `(cell.x*64, cell.y*64)`.
   - Save `data/atlas.jpg` + `data/atlas.json` (`{tile_size, grid}`).
2. Web client `drawMap()`
   - Load `atlas.jpg` once on first map open; cache.
   - Draw the atlas scaled-to-fit; overlay cursor + bookmark rings.
3. Deploy. Test on phone.

### v2 — continuous pan/zoom (half day, matches the spec)

Goal: replace the discrete focused/map modes with one pannable,
zoomable view (matches the original brief: *"you can pinch in and out
and it will show you the map around where you are"*).

- Atlas as background `<img>` with `transform: translate(...) scale(...)`.
- At a zoom threshold, swap in the centered cell's `hqdefault.jpg`
  layered on top of its atlas position.
- Pinch zoom → scale; drag → pan; cursor follows centered cell.

Still no WebGL. CSS transforms handle GPU compositing.

### v3 — WebGL when one of these triggers fires

- Atlas would need to exceed 8192×8192 (>~16k cells at 64px tiles).
- We want animated overlays at 60 fps (heatmap, glow, particle effects).
- We want true mipmapped multi-resolution zoom with smooth crossfades
  between LOD levels.

When that happens: PixiJS, regl, or hand-rolled. Reference architectures:
tldraw, Figma, Google Maps slippy tiles.

## Decisions taken for v1

- **Tile size: 64×64.** Adequate at zoomed-out scale; we don't allow
  intermediate zoom levels yet so jagginess isn't a concern.
- **Aspect: center-crop to square.** YouTube thumbs are 16:9; most have
  action centered. Square keeps the map a clean grid. Reconsidered in
  v2 (might keep 16:9 with `64×36` tiles).
- **Rate limit: 16 concurrent fetches.** Polite to YouTube's CDN; ~3–5
  min total wall time for 10k thumbnails.
- **Atlas regenerates independently.** Not coupled to SOM build — it's
  a separate step (`scripts/09_*`) you run whenever cell assignments
  change.
- **Stale-tile policy:** if a thumbnail 404s during atlas build, leave
  that cell's tile area as dark gray. Re-run the script later picks up
  newly-deleted videos.

## Out of scope for v1

- Continuous pan/zoom UX (deferred to v2).
- Per-cell tag/cluster labels overlaid on the atlas (Phase 6 polish).
- Per-cell color tint by primary tag (Phase 6 polish; useful only when
  many cells lack thumbnails or are visually similar).
- Watch-history heatmap overlay.
