# Cutest Cat Picture Showdown — A Kitten Mid-Yawn in a Cardboard Box

[![make.fun · u-mfnakmal-cutest-cat-picture-showdown-f9f5e429](https://make.fun/badge/u-mfnakmal-cutest-cat-picture-showdown-f9f5e429.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-picture-showdown-f9f5e429?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-picture-showdown-f9f5e429)
[![rank](https://make.fun/badge/u-mfnakmal-cutest-cat-picture-showdown-f9f5e429/lanayahere/cutest-cat-picture-showdown/rank.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-picture-showdown-f9f5e429/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-picture-showdown-f9f5e429)
[![reward](https://make.fun/badge/u-mfnakmal-cutest-cat-picture-showdown-f9f5e429/lanayahere/cutest-cat-picture-showdown/reward.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-picture-showdown-f9f5e429?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-picture-showdown-f9f5e429)

Entry for the make.fun bounty
[Cutest Cat Picture Showdown](https://make.fun/bounty/u-mfnakmal-cutest-cat-picture-showdown-f9f5e429).
`main.py` (Python 3.13, standard library only) draws one picture of a cat
and writes it to `/output/entry.png` (1024×1024 PNG, deterministic across
two runs).

## The picture

A ginger kitten wedged snugly into a cardboard box, caught mid-yawn: big
round glossy eyes, pink nose, open mouth with a tiny tongue, whiskers and
blush cheeks, tabby forehead stripes — and two front paws draped over the
box's front edge, with a striped tail curling out at the right side. Warm
cream background, kraft-box browns, nothing else in the frame, so the cat
is the whole point.

## How it works

Everything is drawn in code. A small 2x-supersampled vector rasterizer
(ellipses, polygons, rounded rectangles, bezier strokes, gradients) paints
onto a plain RGB buffer, which a hand-written PNG encoder (zlib + struct)
writes out. No randomness, no external assets, no network: the same input
always produces byte-identical output.

Run it locally:

```sh
MAKEFUN_OUTPUT_DIR=/tmp/cat-out python3 main.py
```
