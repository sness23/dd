# dikdik.me

A personal browser for video where everything in the world lives on a 2D
map.

You scroll up / down / left / right to move between neighbors. You pinch
to see the map. Like TikTok with a coordinate system — a Self-Organizing
Map of all human video, in the spirit of Marino Auriti's *Encyclopedic
Palace of the World*.

This is a personal project — a more deliberate way to consume media.

## Status

**v0 is live at <https://dikdik.me/web/>**, behind a login. 100×100 SOM over 10,000
YouTube videos drawn from YouTube-8M; atlas-based map view; in-browser
MiniLM semantic search; single recycled `YT.Player`.

Map-view perf on a real phone needed a redesign past the smoke-test
threshold — captured in [`PLAN-mapview.md`](./PLAN-mapview.md).

## Files

- [`init.md`](./init.md) — the original brief
- [`SPEC.md`](./SPEC.md) — the v0 spec we converged on
- [`DECISIONS.md`](./DECISIONS.md) — scoping + implementation decisions,
  with the alternatives we set aside
- [`ROADMAP.md`](./ROADMAP.md) — phased plan, with what's shipped
- [`OPEN-QUESTIONS.md`](./OPEN-QUESTIONS.md) — things we haven't
  decided yet
- [`RESEARCH.md`](./RESEARCH.md) — background reading
- [`PLAN-mapview.md`](./PLAN-mapview.md) — map-view perf analysis +
  phased path (atlas now, continuous zoom next, WebGL eventually)
- [`scripts/README.md`](./scripts/README.md) — data-pipeline runbook
  (steps 00 – 09)
- [`web/README.md`](./web/README.md) — web-client docs + keybindings

## The metaphor

> "The Encyclopedic Palace … the impossible desire to concentrate the
> infinite worlds of contemporary art in a single place."
> — Massimiliano Gioni, on Auriti's tower and the 2013 Venice Biennale

Auriti's tower was 136 stories and 2,322 feet, designed to house "all
the works of man in any field, discoveries made and those which may
follow." We can't build the tower. We can build the map.
