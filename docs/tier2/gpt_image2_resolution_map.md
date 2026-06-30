# gpt-image-2 (ccgoai) — resolution + quality map (integrated with official API docs)

Sources: direct probing (`scripts/probe_image_sizes.py`, 2026-06-30) **+** the two official API docs
(`F:\Resource\Adobe分组API外接文档.md`, `F:\Resource\AZ分组生图外接API.md`). Endpoint `https://www.ccgoai.com/v1`,
model `gpt-image-2`, the 5 keys in `.env.local`.

## ⭐ THE KEY INSIGHT — `quality` unlocks 4K; CHOSEN GROUP = AZ
Two groups were tested on the same endpoint (both reach true 4K). **The user chose AZ and ABANDONED Adobe
(2026-06-30).**

| group | keys | quality rule | 2048×2048 | 3840×2160 (4K) | status |
|---|---|---|---|---|---|
| **AZ (CHOSEN)** | `.env.local` (5) | **MUST send `quality:"high"`** (gateway won't auto-add; without it →1254 degrade) | ✅ | ✅ | **active default** (0.7 / 1.5 元) |
| ~~Adobe~~ | ~~`.env.adobe`~~ | do NOT send quality (auto high-clarity) | ✅ | ✅ | **ABANDONED** (cheaper but dropped; probe sets deleted) |

For AZ the missing piece was the `quality` parameter (verified: `3840x2160`+`quality=high` → true 4K).
`image_bridge._img_body` sends `quality` only when `SE_IMAGE_QUALITY` is set → it is `=high` in `.env.local`.
(`.env.adobe` + `SE_PROBE_ENV` plumbing remain in the scripts but are unused now that Adobe is dropped.)

## Billing tiers (official) — by LONGEST EDGE of the OUTPUT
| tier | longest edge | AZ price (high) |
|---|---|---|
| 1K | ≤ 1024 px | 0.7 元/张 |
| 2K | ≤ 2048 px | 0.7 元/张 |
| 4K | > 2048 px | **1.5 元/张** |

**Important:** this is by *pixels*, not "monitor 2K/4K". So **2560×1440 (longest edge 2560 > 2048) bills as 4K**,
even though it's QHD. For the cheaper **2K tier you must keep the longest edge ≤ 2048** (e.g. 2048×2048, 2048×1152).

## Official recommended sizes (both docs)
| use | size | tier |
|---|---|---|
| 1K square | `1024x1024` | 1K |
| 2K square | `2048x2048` | 2K |
| 2K landscape 16:9 | `2048x1152` | 2K |
| 2K portrait 9:16 | `1152x2048` | 2K |
| **4K landscape** | **`3840x2160`** | 4K |
| **4K portrait** | **`2160x3840`** | 4K |
| auto | `auto` | — |
Custom sizes must be supported by the config; **width/height multiples of 16** recommended.

## Empirical confirmation
- **WITH quality=high:** `2048x2048` ✅, **`3840x2160` (4K) ✅** (true native). 4K = real.
- **WITHOUT quality** (early probes — do not use this mode): only a discrete set rendered (1536×1024, 2048²,
  2560×1440, 2560×1600, 2560², 2816², 2880²); everything larger (incl. all 4K) degraded to 1254. This was the
  no-`quality` behavior, now superseded.

## What to use (recommendation)
- **True 2K (cheap, 0.7元):** `2048x2048` (square) or `2048x1152` (16:9). Longest edge ≤2048.
- **True 4K (1.5元):** `3840x2160` (16:9 UHD, 8.3 MP) or `2160x3840` (portrait). Much higher detail than 2K.
- Each render: `quality=high`, `n=1`; 4K is slower (allow a long window / 30-min ceiling); never upscale —
  a sub-target degrade is rejected by `SE_IMAGE_MIN_LONG_EDGE`.

## Current project config (.env.local)
`SE_IMAGE_MODEL=gpt-image-2` · `SE_IMAGE_QUALITY=high` · `SE_IMAGE_SIZE=2560x1440` (user-chosen; NB bills as 4K) ·
`SE_IMAGE_MIN_LONG_EDGE=2048` · pending-aware polling on. The 2K-vs-4K comparison render uses 2048×2048 vs
3840×2160 so the user can pick the final default after seeing both (`scripts/r4_render_2k4k_compare.py`).
