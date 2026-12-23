# Open questions

Things that aren't yet decided. Ordered by how blocking they are.

## Continuous pan/zoom (Phase v2 of `PLAN-mapview.md`)

The discrete focused/map switch works, but the original brief said
*"you can pinch in and out and it will show you the map around where
you are."* That implies a single pannable, zoomable view with the
atlas as the substrate. Half a day's work; gates closing the gap to
the brief.

Specifically: how do gestures map?

- **Pinch** → continuous zoom (smooth scale).
- **Drag** → pan when zoomed out.
- **Tap on a cell** → zoom in to that cell, autoplay.
- **Tap on the focused cell** → toggle pause/play (today's behavior).
- **Swipe** while focused → next neighbor (today's behavior).

Disambiguating tap-on-cell vs tap-on-focused will need a small
threshold (tap counts as "zoom into cell" only when zoomed out past
some scale).

## YouTube Takeout → bookmarks.json

Right now `data/bookmarks.json` is a hand-edited stub. The natural
upgrade is parsing a YouTube Takeout export (Subscriptions /
Watch Later / Liked Videos CSVs) into the same JSON format. ~50 LOC.

Open: do we also want a per-bookmark *category* field (liked vs.
watch-later vs. subscribed) so the overlay can color-code by source?
Probably yes for visual variety, but adds UI complexity.

## Adding bookmarks from the UI

Today the file is read-only at runtime. To add bookmarks from the
phone, we'd need either:

- A small backend that writes to `bookmarks.json` on the server (gives
  up the static-site property).
- A client-side approach (localStorage list, exportable as JSON later;
  merged with `bookmarks.json` at load time).

The second is more in keeping with the static-everywhere ethos.
Defer until there's a real bookmark workflow.

## Atlas regeneration policy

The atlas is built from `som.json` by `scripts/09_build_atlas.py`. It
takes ~3–5 min for 10k thumbnails. Currently the workflow is:

1. SOM changes → regenerate atlas → rsync.

Open: do we need a "hot path" that updates the atlas in-place when
just one cell's video changes? Probably not for a long time —
incremental SOM training is its own can of worms.

## Dead-cell handling

If a video goes dead between SOM training and a user opening the app,
the cell shows YouTube's "video unavailable" inside the IFrame. The
swipe still works (you swipe past it).

Open: do we want to actively detect and silently swipe past dead
cells? Or show a "deleted" gravestone graphic? Or queue them for
re-assignment in a background job? At 93% liveness on first build,
this is rare enough to defer.

## Embedding refresh

YT-8M's audio+visual embeddings predate CLIP. They're good enough for
v0, but re-embedding the corpus with a modern model (CLIP, SigLIP)
would give:

- Better-organized SOM topology.
- Honest cross-modal search (instead of the title+tags-side
  workaround we have now).
- Compatible with anything-to-video search (text, image, audio).

Cost: one compute pass (a few hours on a GPU). Worth doing once;
worth deferring until v0 search quality is actually measured.

## When to add multi-video cells

Today: one video per cell. A SOM cell naturally clusters many similar
videos; we just pick one representative. Multi-video cells would let
each cell hold a stack you swipe through before crossing into the
next cluster.

This is a meaningful UX change. Defer until we have something to
test it against.

## Privacy of the personal overlay (post-Takeout)

Once `bookmarks.json` contains actual watch history, the basic-auth
gate is the only thing between it and the open internet. Options when
that bites:

- Rotate to a strong password (minimum).
- Cloudflare Access / OAuth in front of the ALB.
- Hash the bookmark IDs server-side and store the mapping
  client-side only (so the static file doesn't reveal what you watch).

## Visual map polish (Phase 6.5)

Listed in ROADMAP. Open sub-questions:

- Cluster labels: derive from the most-common tag in a region. Need a
  region-detection pass (k-means on cell centroids? Hierarchical?
  Just the top tag of every Nth cell?).
- Watch-history heatmap: store visited cells in `localStorage`; render
  as a warm overlay on the map. Easy.
- Smooth swipe animations: currently snap. CSS transition on the
  thumbnail + iframe swap is straightforward.

## Closed since the original spec

- ✅ *Bookmarks import path* — file-based for v0; Takeout deferred.
- ✅ *Backend or no backend?* — static + nginx behind ALB.
- ✅ *Zoomed-out map appearance* — atlas image; cluster labels are a
  Phase 6.5 polish item.
- ✅ *SOM grid size for v0* — 100×100.
- ✅ *Search model location* — client-side via @xenova/transformers.
- ✅ *Sound / autoplay on mobile* — mute-default, unmute on first
  interaction.
- ✅ *Mobile gesture conflicts* — `touch-action: none` on root
  handles it cleanly; verified on a real phone.
- ✅ *One video per cell vs. clusters* — one per cell; multi-cell
  deferred as a discrete v1 feature.
