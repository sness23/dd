# Background research

Quick notes on the concepts and prior art the design rests on.

## Self-Organizing Maps (SOMs)

A SOM (Kohonen network) projects high-dimensional vectors onto a 2D
grid such that nearby cells contain semantically similar inputs.
Trained unsupervised by iteratively moving the closest cell — and its
neighbors — toward each input vector.

For our use: feed in YT-8M's 1152-d (1024 visual + 128 audio)
embeddings, get a 2D layout for free. The neighborhood property is
what makes "swipe right = next similar video" actually meaningful.

Prior art on SOMs for video navigation: Barecke et al., [*Using
Self-Organizing Maps to Support Video
Navigation*](https://link.springer.com/chapter/10.1007/11840817_42).

## The Encyclopedic Palace

Marino Auriti, an Italian-American mechanic in rural Pennsylvania,
filed a patent in 1955 for *Il Palazzo Enciclopedico del Mondo* — a
136-story, 2,322-foot tower intended to house "all the works of man
in any field, discoveries made and those which may follow." He built
an 11-foot model. The tower was never built.

Massimiliano Gioni borrowed the name for the 55th Venice Biennale
(2013), calling Auriti's dream "as dizzyingly absurd as" the
biennale's own mandate to concentrate all of contemporary art in one
place.

dikdik.me is in the same spirit, downscaled to one person's video
diet.

References:
[Wikipedia](https://en.wikipedia.org/wiki/The_Encyclopedic_Palace_of_the_World),
[Frieze](https://www.frieze.com/article/encyclopedic-palace),
[Artsy on Gioni](https://www.artsy.net/article/editorial-venice-biennale-curator-massimiliano-gioni-carries-the).

## YouTube-8M

Google's labeled video dataset. ~8M YouTube IDs, ~3,800+ visual
entity labels from the Knowledge Graph, multi-label per video. Ships
with precomputed audio + visual features (1024-d visual via
Inception, 128-d audio via a VGG-style model), PCA-quantized,
designed to fit on a single disk.

Key caveats for our use:
- **Link rot.** Many of the original IDs are dead now. Liveness
  filter required at ingest.
- **Not Shorts.** Mostly horizontal, full-length YouTube videos. The
  "vertical only" UX from the original brief is incompatible with the
  raw 8M corpus — we dropped that constraint for v0.
- **Feature freshness.** Embeddings predate CLIP. Good enough for v0;
  a re-embedding pass with a modern model is a future option if
  retrieval / search quality lags.

References:
[research.google.com/youtube8m](https://research.google.com/youtube8m/),
[arXiv:1609.08675](https://arxiv.org/pdf/1609.08675),
[AWS Open Data registry](https://registry.opendata.aws/yt8m/).

## Infinite canvas / pan + pinch-zoom

Well-trodden UI pattern. Pan with drag, zoom with wheel (desktop) or
pinch (touch). Examples: Endless Paper, tldraw, Figma.

The hard part isn't the canvas — it's playing video inside it
cheaply. Our answer: only the focused cell ever holds a player;
everything else is a thumbnail. See [Codrops "Infinite
Canvas"](https://tympanus.net/codrops/2026/01/07/infinite-canvas-building-a-seamless-pan-anywhere-image-space/)
for the pattern.

## YouTube IFrame API

Standard, ToS-clean, free playback in mobile Safari. Constraints we
care about:

- Each player instance is heavyweight (its own JS context and
  controls). **Solution:** single recycled player.
- Mobile Safari autoplay requires `muted` and/or a prior user
  gesture. **Solution:** mute-by-default, unmute on tap.
- No native preload-next. **Solution:** warm a second hidden player
  in the predicted swipe direction when perf demands.
- Communication is via `postMessage` — laggy but workable.

Reference: [developers.google.com/youtube/iframe_api_reference](https://developers.google.com/youtube/iframe_api_reference).
