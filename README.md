# sholdest-penguin-lighthouse-01

[![make.fun · u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/opzsi/sholdest-penguin-lighthouse-01/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/opzsi/sholdest-penguin-lighthouse-01/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)

One image: a penguin on the night shift alone at a tiny lighthouse.
Nightcap on, scarf flying, cocoa in one flipper, the other flipper
turning the lamp crank while he yawns, keeping the beam lit for three
sleepy boats drifting past with their Zzz. A spare bulb rides in his
belly pocket, just in case.

The picture is drawn entirely by code. `main.py` is a small
supersampled span rasteriser in pure Python standard library
(ellipses, polygons, capsules, arcs) plus a zlib PNG writer.
No external assets, no image libraries, no fonts.

## Run

```sh
python3 main.py
```

Writes one 1024x1024 PNG to `/output/entry.png` (well under 1 MiB).
