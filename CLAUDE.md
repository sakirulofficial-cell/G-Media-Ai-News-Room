# CLAUDE.md — permanent instructions for G Media AI Newsroom

This file is read by Claude Code at the start of every session. Follow it for all work in this repository.

## Project

AI-assisted newsroom for **G Media**, a Bengali digital media organisation that runs the brands **G Eye** and
**G Bangla** (West Bengal, India). The system monitors news sources, helps editors verify and prioritise stories,
drafts Bengali content, design kits (editors design posters themselves) and optional branded posters, and notifies the team on Telegram. **Humans make every editorial
decision and publish everything manually.**

The owner has no coding experience: **explain all progress, instructions and questions to the owner in Bengali**,
in plain language. Code, comments, commit messages and identifiers stay in English; user-facing UI text is Bengali.

## Non-negotiable rules

1. **Never auto-publish.** No code may post to Facebook, Instagram, YouTube or any public platform. Do not add
   publishing integrations, and never ask for social-media passwords or publishing/access tokens.
   Telegram is allowed only as an internal team channel.
2. **Never fabricate.** Generated text may only use facts from the source articles. No invented quotes, numbers,
   names or events. Keep `newsroom/ai/guards.py` checks on every generated text, whatever the provider.
   Quotations are only ever copied verbatim from a source (`newsroom/quotes.py`): never paraphrased, shortened or
   translated, and never attributed to a speaker the source text does not name. Sample/test speakers are fictional.
3. **Human approval is mandatory.** Content is final only after a named editor completes the approval checklist
   (`newsroom/content.py`). Any edit after approval returns the story to draft. Unapproved posters carry a
   DRAFT watermark; sample-data posters carry a SAMPLE watermark.
4. **Images:** only owned/licensed photos with a credit line, or AI images with a visible
   "AI-generated illustration" label. Never present an AI image as a real photograph of a real event.
5. **Always show sources:** original links and timestamps travel with every story, caption and package.
6. **Flag, don't hide, risk:** uncertain claims, misinformation patterns and Meta-policy/legal risks are shown to
   the editor (`newsroom/verification.py`). Never promise virality or monetisation eligibility.
7. **No paid APIs or public deployment without the owner's explicit permission.** Defaults must stay safe:
   `APP_MODE=test`, `NEWS_SOURCE_MODE=sample`, `AI_PROVIDER=mock`, `ALLOW_PAID_API=false`,
   `TELEGRAM_ENABLED=false`. Paid AI requires live mode + opt-in + key, and is capped by budgets in
   `newsroom/ai/cost.py`.
8. **Secrets** live only in `.env` / environment variables. Never commit them, store them in SQLite, print them
   or include them in error messages (use `newsroom/security.py`). The GitHub repository is public.

## Tech stack

Python 3.11+, Streamlit (dashboard), SQLite (WAL), APScheduler (worker), Pillow + libraqm (Bengali posters),
feedparser/requests (RSS), Telegram Bot API, Anthropic SDK (optional paid provider), Playwright (browser tests),
FFmpeg (Phase 2 video), Docker.

## Layout

```
newsroom/            core package (no Streamlit imports here)
  config.py          settings from env (.env)        security.py   secret masking
  db.py              SQLite schema + queries          textutils.py  Bengali text/time helpers
  fetcher.py         sample data / RSS fetching       dedup.py      URL + headline duplicate detection
  categorize.py      category & region keywords       verification.py  verification assistance flags
  scoring.py         editorial priority score 0-100   pipeline.py   one monitoring cycle
  priorities.py      WB-first leader/politics list    quotes.py     verbatim quote finder + speaker
  design_kit.py      theme/text/news/sources kit for editors who design posters themselves
  content.py         generate/edit/approve/package    poster.py     poster renderer
  brands.py          brand settings, logos, fonts     telegram.py   Telegram notifier (dry-run default)
  worker.py          APScheduler 24x7 worker          digest.py     5-minute update bulletin
  ai/                providers: mock (free), anthropic (paid); cost.py budgets; guards.py anti-fabrication
app/                 Streamlit dashboard (main.py + views/)
config/sources.yaml  RSS sources with reliability tiers
config/priorities.yaml  WB/national leaders & political keywords (names only; dashboard copy in data/ wins)
sample_data/         FICTIONAL sample news for test mode
assets/fonts/        bundled OFL Bengali fonts
tests/               pytest suite (test_dashboard_e2e.py runs with RUN_E2E=1)
docs/                PHASES.md (roadmap), COMPLIANCE.md (editorial & Meta checklist)
```

## Commands

```bash
pip install -r requirements-dev.txt
python -m pytest                       # unit/integration tests (must pass before every commit)
RUN_E2E=1 python -m pytest tests/test_dashboard_e2e.py   # browser test (needs Playwright Chromium)
python -m newsroom.worker --once       # one monitoring cycle
streamlit run app/main.py              # dashboard on http://localhost:8501
```

## Working conventions

- Work on a feature branch and open a pull request for the owner's review; never push to `main` directly.
- Add or update tests with every behaviour change; keep the safety tests in `tests/test_safety_controls.py` green.
- Keep the dashboard mobile-friendly (test at ~390px width) and all UI text in Bengali.
- Prefer simple, transparent rules the editors can read and adjust over opaque logic.
- Sample data must stay obviously fictional (example.com links, "নমুনা" source names).
- When Meta policies are referenced, link to official Meta pages and tell the owner to check the current version;
  do not state policy details as guaranteed facts.
- Update `docs/PHASES.md` when a phase item is completed.
