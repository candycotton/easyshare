# alif.laam.mim.ra studio

Makes verified Islamic posts (images 1080×1350 and Reels 1080×1920) on calm, film-like
backgrounds, and queues them for approval. It sits **next to** the existing posting
system and does not change it.

## 1. What already exists (unchanged)

| Part | Where | What it does |
|---|---|---|
| Image hosting | this repo, `almeemra/img/*.jpg` | public raw.githubusercontent URLs for Instagram |
| Plan | `almeemra/manifest.json` | one entry per date: morning carousel, midday image, evening carousel, captions |
| Publishing | 3 Claude scheduled tasks (07:15, 12:40, 14:20 Berlin) | read `manifest.json`, post to @alif.laam.mim.ra through the Windsor.ai Instagram connector |

The studio never edits `manifest.json`, `almeemra/img/` or those three tasks.

## 2. How the studio works

```
content/bank.json ──► 1 select next item (type weights, least used, no same type twice)
                      2 verify   (Quran from corpus by reference · hadith/dua searched in the collection)
                      3 theme    (item themes → background categories, studio/themes.py)
                      4 background: reuse from library (no repeat within N posts) or generate (budget-checked)
                      5 typography (Pillow + libraqm: shaping, RTL, harakat; auto size, colour, scrim)
                      6 render image (JPEG) or Reel (FFmpeg: seamless loop, grade, grain, static text, silence)
                      7 caption + hashtags (templates only)
                      8 validate (verification, source, contrast per line, size, codec, duration, no repeat)
                      9 queue → almeemra/queue.json (status pending_approval)
                     10 record usage (library.json) and, after posting, the publish result
```

### Verification rules
* **Quran**: an item stores only `quran_ref` (surah, ayah range, optional word range). The
  text is copied from the Tanzil simple text (fawazahmed0/quran-api). It cannot be mistyped.
* **Hadith / dua / educational**: the exact wording you store is searched for in the Arabic
  text of the cited collection (Bukhari, Muslim, Abu Dawud, Tirmidhi, Nasa'i, Ibn Majah,
  Malik, Nawawi, Qudsi; fawazahmed0/hadith-api).
  * ≥ 92 % word match → `auto_verified`; 75–92 % → `needs_review`; less → `blocked`.
  * Outside Bukhari/Muslim the item also needs `grade` and `grade_by`.
  * The dataset numbers Muslim and Tirmidhi differently from the usual references (e.g.
    Muslim 2721 is #6904 there). The dataset number is stored next to your reference.
  * Any extra line (`note`) is checked too: no paraphrase is shown as a quotation.
* **Reflections** are your own words: they render, but stay `needs_review` until you set
  `"verification_override": {"status": "approved", "by": "Anas", "date": "YYYY-MM-DD"}`.
* `blocked` can never be overridden.

Run `python -m studio.cli verify` after editing the bank.

### Typography
* Fonts: Amiri (Arabic), Cormorant Garamond (translation, handle). Both OFL, in `fonts/`.
* Size: the largest size whose block uses ≤ 62 % of the text area (negative space), else the
  largest that fits, else the item is refused ("split into a carousel").
* Position: top, centre or bottom of the safe area, whichever is calmest in the background.
  Reels keep clear of Instagram's interface (`typography.reel_safe_area`).
* Colour: ivory-on-dark or ink-on-light, whichever needs the lighter scrim. Every line,
  including small labels and sources, must reach `min_contrast` (WCAG 4.5:1) against the
  brightest/darkest 5 % of pixels under it, so the scrim is strengthened until it does.

### Reels
AI clips are 5 s. FFmpeg cross-fades the clip's tail into its head (a seamless loop), loops
it to the reading time (`3 s + words ÷ 2 per s`, 8–15 s, up to 30 s for long texts),
applies the film grade and grain, overlays the static text, adds silence (or a looped
ambient track) and encodes H.264/AAC with `+faststart`. A cover JPG is saved next to it.

## 3. Configuration (`studio/config.yaml`)

| Setting | Default | Meaning |
|---|---|---|
| `publishing.auto_publish` | **false** | publisher task may post approved items |
| `publishing.manual_approval` | **true** | new posts wait as `pending_approval` |
| `generation.paid_enabled` | **false** | paid AI generation (also needs the run's `allow_paid`) |
| `generation.provider` | fal | fal, runway (video only), higgsfield (not wired yet), placeholder |
| `budget.monthly_usd` / `max_per_run_usd` | 15 / 5 | hard caps, checked before every call; spend in `almeemra/library/spend.json` |
| `schedule.image_to_video_ratio` | 3:1 | 3 images then 1 Reel |
| `schedule.posts_per_day`, `post_time` | 1, 18:30 | used by the publisher task |
| `schedule.content_type_weights` | quran 3, hadith 3, dua 3, reflection 1, educational 2 | mix |
| `background_categories` | nature, architecture, abstract, archival | which subjects exist |
| `library.min_gap_between_reuse` | 6 | a background is not reused within 6 posts |
| `library.allow_people` | false | no people/faces in generated scenes |
| `palette`, `film_look`, `typography`, `reels`, `captions` | | look and feel |

Secrets (GitHub → Settings → Secrets and variables → Actions): `FAL_KEY`, optionally
`RUNWAY_API_KEY`. Never put keys in the repo.

## 4. Running it

Local (from `studio/`): `pip install -r requirements.txt` (needs FFmpeg and libraqm), then

```
python -m studio.cli verify                      # check the content bank
python -m studio.cli plan                        # library status + cost to fill it
python -m studio.cli samples                     # 5 images + 5 Reels, dry run
python -m studio.cli run --count 3 --dry-run     # next posts, nothing written to the repo
python -m studio.cli build-library --images 10 --videos 5   # generate (paid if both switches on)
python -m studio.cli status <post-id> approved   # approve / reject
python -m studio.cli record <post-id> published --media-id 123
```

GitHub: Actions → **studio** → Run workflow. `dry_run` is on and `allow_paid` is off by
default; renders are attached to the run as an artifact. **studio-record** approves,
rejects or records a post and commits `queue.json`. The daily schedule is commented out
in `studio.yml` until you enable it.

### Publishing (not enabled)
Publishing stays with Claude scheduled tasks and Windsor, like the athkar plan. When you
switch `auto_publish` on, a new scheduled task would: read `queue.json` from the raw URL,
take the oldest `approved` item, check `auto_publish` in `config.yaml`, confirm the account
id `17841445716101097` is @alif.laam.mim.ra, then call Windsor `create_image_post`
(`image_url`, `caption`, `is_ai_generated`) or `create_video_post` (`video_url`,
`cover_url`, `caption`, `share_to_feed: true`, `is_ai_generated`), post exactly once, and
record the result with the **studio-record** workflow.

## 5. Providers (checked December 2026, re-check before buying)

| Option | API? | Images | Video | Notes |
|---|---|---|---|---|
| **fal.ai** (default) | yes, REST queue | FLUX1.1 [pro] $0.04/MP; FLUX.1 [dev] $0.025/MP | Kling 2.5 Turbo Pro i2v $0.07/s; cheaper MiniMax/Wan models | one key, many models, pay per output |
| Runway | yes | — | Gen-4 Turbo $0.05/s (720p) | $10 minimum top-up; upscaled to 1080 by FFmpeg |
| Higgsfield API | yes (separate dollar wallet) | many | many | website/MCP credits do not cover API use; adapter left to finish |
| Gemini API / Vertex | yes | Nano Banana ≈ $0.04–0.07/image | Veo on Vertex, per second | Veo reportedly removed from the Gemini Developer API (Google forum); Vertex needs a GCP project |
| Google Flow | **no official API** | | | consumer app; only unofficial browser-automation wrappers (account risk) |

Default plan: 50 stills ≈ $4 and 30 clips (9:16 still + 5 s Kling) ≈ $14, so **≈ $18
once**. After that the library is reused, and new generation is only needed for variety.

## 6. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `Pillow was built without libraqm` | install `libraqm0 libfribidi0 libharfbuzz0b`; Arabic would render unjoined otherwise |
| `blocked: text not found` | wording or collection is wrong; compare with the collection, fix `text` |
| `needs_review: wording differs (85%)` | small differences (e.g. an extra word); copy the collection's wording |
| `needs_review: outside Bukhari/Muslim` | add `grade` and `grade_by` |
| `text too long for one frame` | shorten, or post it as a carousel |
| `paid generation is off` | expected; set `generation.paid_enabled: true` and tick `allow_paid` |
| `would pass the monthly cap` | raise `budget.monthly_usd` or wait for next month |
| `missing secret FAL_KEY` | add it under Actions secrets |
| `placeholder background: not for publishing` | dry-run backgrounds; build the library with a paid provider first |
| Instagram rejects a Reel URL | raw.githubusercontent serves `application/octet-stream`; enable GitHub Pages for the repo and set `account.public_base_url` to the Pages URL |
| corpus download fails | the run needs github.com/raw access; cached in `~/.cache/almeemra-studio` |
| Reel looks jumpy at the loop | raise `reels.crossfade_loop_seconds` (1.0 → 1.5) |
