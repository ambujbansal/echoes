# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added

- Guided play flow (end-to-end loop from anywhere, shared across browser and CLI in `src/echoes_core/flow.py`):
  - **Narrative reactions, clues, and flags:** optional `clue` on each echo and `reply` on each choice (in `echo.schema.json` and documented in `content/schemas/README.md`, validated as strings when present). All three bundled packs now include clues, in-fiction phone replies for every choice, and thread flags. `ProgressService.complete_echo` now records the chosen choice's `flags` into `PlayerState.flags` (persisted in saves).
  - **Flow endpoints:** `GET /api/flow` (next signal preview, progress, clue log, flag threads, journey proposal) and `POST /api/play/open` (opens next unfinished echo or `echo_id`, Story-unlocking it automatically without GPS or cooldown; clean `finished: true` response when the city is complete). `POST /api/respond` now also returns `reply`, `clue`, `token_awarded`, `flags_added`, `flags`, `completed`, `total`, `next_echo_id`, `next_echo_title`, `pack_completed`, and `ending_summary` while keeping `ok`, `ending`, `tokens`.
  - **Browser Play tab (new default screen):** four-tab phone nav (**Play**, **Inbox**, **Map**, **Archive**). One button starts or resumes the next echo (automatic Story unlock), shows the incoming message bubble, full memory, and **Clue uncovered** card, and offers the three tone replies. After answering, a chat transcript shows your reply and the sender's in-fiction response, new threads, token gain, and ending tendency, with a one-click **Next echo** button. Finishing a city shows an ending screen with all uncovered clues, replay option, and an **Incoming message** card proposing the next city via fictional journey (which drops straight into that city's Play flow). The right-hand **Case Notes** panel lists uncovered clues, threads from replies, and ending tendency.
  - **CLI `play` command:** `py play.py play` runs the same loop interactively in the terminal (story-unlocks each echo automatically, saves after every step, resumes on the next run). Non-interactive options: `--tones comfort,confront,silence` and `--limit N`. City completion prints the ending and suggests the next city's fictional dispatch.

- Play-from-anywhere pivot (no physical travel required, mystery intact):
  - **Story mode and Story unlock:** `UnlockMode.STORY` and `PlayerState.story_mode` (persisted in saves, backwards compatible with `save_version` 1). Story unlock (`GameSession.unlock_story`, `POST /api/unlock/story`, CLI `story <echo_id>`) reveals the full memory and awards a token without GPS or travel, and bypasses the 24-hour wait on completion. Story mode (`POST /api/mode`, CLI `--story` flag, browser sidebar toggle) removes daily-time and day-index locks so any accessible echo can be played immediately. Optional GPS visit and deduction unlocks remain available for on-location exploration; entitlement/paywall rules are unchanged.
  - **In-app city selection, fictional phone-message dispatch, and per-city saves:** `src/echoes_core/packs.py` discovers valid packs (directory, pack id, or city name via `resolve_pack_ref`) and reads optional `pack.json` metadata (`city`, `title`, `tagline`, `sender`, `dispatch_message`; schema in `content/schemas/pack-manifest.schema.json`). The browser sidebar now has a city `<select>`, a Story mode toggle, and an incoming phone-message card proposing another city with a one-click fictional journey button. Server endpoints: `GET /api/packs`, `POST /api/packs/select` (`pack_id`, optional `story_mode`), `POST /api/unlock/story`, `POST /api/mode`, plus `--extra-pack` on `serve.py`/`echoes-serve`. `/api/state` includes `packs`, `active_pack_id`, `active_pack`, `journey_proposal`, and `state.story_mode` (existing keys unchanged). Switching cities uses per-city save files (`save--<pack_id>.json` beside `--save`, while the default pack keeps `--save`), and `--pack` on both CLI and server accepts a directory path, pack id, or city name.
  - **Three bundled city packs** (all validated in CI): `pilot-city` ("Old Harbor — The Borrowed Phone", 5 echoes, existing `echo_001`–`echo_005` unchanged), plus two new CC BY 4.0 fictional mini-mysteries: `port-vesper` ("Port Vesper — Salt Signal", 3 echoes) and `ashford` ("Ashford — Platform Zero", 3 echoes). CLI `packs` (`--json` supported) lists selectable cities. Wheel `data-files` include all three bundled packs and their `pack.json` manifests.

- Content validator hardening ([#18](https://github.com/ambujbansal/echoes/issues/18)): type/schema checks (non-empty narrative strings, finite coordinates in range, positive finite radii, integer `day_index`/`act >= 1` with booleans rejected, string `flags`), unique choice IDs per echo, exactly one choice per tone (`comfort`/`confront`/`silence`), and schedule reachability rules (`day_index` contiguous from 1, matching `GameSession` day advancement). Malformed JSON or missing pack files now raise `ContentError` and exit cleanly with actionable messages instead of tracebacks. Reference schemas updated and documented in `content/schemas/README.md`; CI validates both the pilot pack and `examples/custom-pack/`.
- Mock GPS route harness and device test plan ([#20](https://github.com/ambujbansal/echoes/issues/20), M2 readiness + M1 helper): `tools/mock_route.py` generates deterministic 8-point approach/departure routes (table for DevTools Sensors, JSON, or timed walking-speed GPX 1.1) and `--replay` verifies in-radius unlocks and out-of-radius rejections over HTTP against the local server. Added `docs/DEVICE_TEST_HARNESS.md` covering physical device matrix requirements, USB `adb reverse` loopback phone-GPS play without public tunnels/LAN exposure, mock-route procedures, permission/accuracy/staleness/battery checklists (clearly separating current prototype behavior from M2 target rules), and AR/non-AR fallback acceptance. Physical Android device assignment remains open. Also documented the USB `adb reverse` option in `docs/MOBILE_WEB.md` and `docs/PLAYTEST_FINDINGS.md`.

### Changed

- Settled and documented the open-source vs. commercial boundary ([#21](https://github.com/ambujbansal/echoes/issues/21)): this repo (engine, prototype, tools, pilot/community packs) stays MIT/CC BY 4.0 forever with no paywall or entitlement check and nothing relicensed; a separate official mobile app (outside this repo) may sell a one-time unlock at echo 15 (with restore, no ads/consumables) for native polish, a proprietary 60-echo official campaign, and optional sync, still gated on M3. Consistent policy across `README.md`, `CONTRIBUTING.md`, `docs/OPEN_SOURCE_GITHUB_PLAN.md`, `docs/MILESTONES.md` rule 6, `game/README.md`, and `backend/README.md`.

## [v0.2.2] - 2026-12-27

**Community polish, custom pack example, contributor automation, and mobile-web PWA**

### Added

- Minimal custom city pack in `examples/custom-pack/` plus README guidance for `--pack`, `ECHOES_PACK`, validation, browser usage, and licensing in [PR #14](https://github.com/ambujbansal/echoes/pull/14) by [@8Ashwinee](https://github.com/8Ashwinee) (closes #11).
- Mobile-web pass: installable PWA manifest and 192/512 icons, offline UI shell service worker (never caches `/api/*`), small-screen responsive layout with safe-area insets, and `docs/MOBILE_WEB.md` (LAN play, HTTPS tunnel for phone GPS, install steps, playtest checklist).
- Contributor triage automation: issue/PR forms, PR template, CODEOWNERS, path-based labeler, welcome/claim guidance, stale nudges, DCO sign-off check, and `tools/triage_report.py`.
- Regression tests for example-pack validation and CLI loading (`--pack` / `ECHOES_PACK`) plus PWA asset checks, bringing the suite to 28 tests.

### Changed

- Browser geolocation errors now explain the HTTPS requirement on insecure LAN origins; offline shell shows a clear "local server unavailable" notice.
- Browser prototype keyboard focus and announcements improved in [PR #12](https://github.com/ambujbansal/echoes/pull/12) by [@YoussefChlih](https://github.com/YoussefChlih): focus moves to the echo detail heading after selection and responses, to the first enabled response choice after unlocking, echo-list focus rings sit inside the item, and toast announcements use `aria-atomic` and clear after hiding. Follow-up Firefox verification is tracked in #13.
- Branch protection on `main` requires PRs, an up-to-date Python 3.10-3.13 CI matrix, and DCO sign-off (existing merged commits are grandfathered).

## [v0.2.0] - 2026-12-20

**Location-first browser map, geolocation, and accessibility**

### Added

- Phase 2 location loop in the local browser prototype:
  - `/api/state` now includes map-ready locations (coordinates, radius, linked echoes) and `/api/locations` lists them.
  - **Map** tab renders a schematic city map from pack coordinates with keyboard-accessible pins, a text location list, accuracy readout, and player marker.
  - **Use my location** / **Unlock with my GPS** request browser geolocation on demand with a timeout and plain-language permission/accuracy errors; demo visit remains available as a fallback.
  - Server-side visit unlock now requires real `lat`/`lng` or an explicit `demo: true` flag instead of silently using the location's own coordinates.
  - Accessibility: skip link, visible focus rings, `aria-pressed` screen nav, arrow-key echo list, `aria-live` toast, and semantic landmarks.
  - `tests/test_server.py` covers map payloads, far/near proximity checks, visit -> respond persistence, demo gating, and static accessibility hooks.
- `docs/Phase_2_Location_Loop_Plan.md`: scope, acceptance criteria, risks, and test plan for this phase.

### Changed

- README, CONTRIBUTING, and local setup command blocks now use plain text fences so copy-pasted commands render literally without PowerShell syntax-highlighting artifacts (`py -m pip`, `echoes-serve`, `tools/validate_content.py`).
- Added `tools/sync_status.py` and a CI check to keep the release version, pytest count, and pilot-pack totals in sync with `pyproject.toml`, `CHANGELOG.md`, pytest, and content files.
- Added a "Play without cloning & tooling hooks" section to README and the landing page covering JSON list mode, one-command local browser launch, and custom `ECHOES_PACK` usage.
- Refreshed the 1280x640 social preview card for v0.1.2 and the landing page; added absolute Open Graph/Twitter image metadata.
- Added contributors/community packs notes and linked the pinned welcome issue and discussions from the landing page.
- Removed the machine-specific clone path from `docs/LOCAL_SETUP.md` and documented `sync_status.py` in contributor setup.

## [v0.1.2] - 2026-12-20

**JSON list output and contributor polish**

### Added

- `--json` output mode for `play.py list` and `echoes list` (community contribution by [@Song-d-s](https://github.com/Song-d-s) in PR #6, closes #1): stdout-only JSON with `echoes` (`id`, `day_index`, `title`, `district`, `status`) and `summary` (`tokens`, `completed`, `ending`), plus CLI tests.
- README "Not ready to clone?" callout linking the GitHub Pages landing page under the walkthrough.
- Custom city-pack remix FAQ in `CONTRIBUTING.md` clarifying MIT code vs. CC BY 4.0 narrative/city packs.
- Starter issue for a minimal `ECHOES_PACK` example and a public playtest-notes discussion.

### Changed

- Roadmap updated with explicit v0.1.0, v0.1.1, and v0.1.2 milestones; landing page test count and community credit refreshed.
- Repo homepage, discussions, and release notes synced with the merged community PR.

### Community & playtest takeaways

- **First external PR merged:** @Song-d-s's fork added `--json` output requested in issue #1.
- **No-clone preview matters:** the Pages landing page and walkthrough GIF answer "what is this?" before setup.
- **Scriptability was the top ask:** structured `list` output came directly from contributor feedback.
- **Pacing needs test guidance:** one-echo-per-day is intentional; document `reset` and memory-flood testing for playtesters.
- Full notes: [Playtest notes from the 5-echo pilot slice](https://github.com/ambujbansal/echoes/discussions/10).

## [v0.1.1] - 2026-12-20

**Docs, landing page, and installable package**

### Added

- GitHub Pages landing page at <https://ambujbansal.github.io/echoes/> with quickstart, walkthrough, wireframes, and roadmap.
- 17-second animated walkthrough GIF in the README (`docs/demo_walkthrough.gif`) generated from real CLI output by `tools/generate_demo_gif.py`.
- Console entry points `echoes` and `echoes-serve` via `pip install -e .`; wheels bundle the pilot city pack and web assets.
- Pack directory resolver (`ECHOES_PACK`, repo checkout, or installed package data).
- README install section, scoped `game/` and `backend/` placeholders, and explicit dual-license guidance in `CONTRIBUTING.md`.
- Pinned welcome and roadmap discussions.

### Fixed

- README formatting, cross-platform notes, and project structure links.

## [v0.1.0] - 2026-12-20

**Playable Pilot Slice**

First public prototype release: a playable local slice of *Echoes of Yesterday*.

### Added

- 5-echo pilot content pack with real-world locations and three-tone response choices (`comfort`, `confront`, `silence`).
- Visit unlock (GPS-radius rule in core logic; simulated in the prototype) and deduction unlock (standard memory, no token).
- Tone history and ending tendency evaluation (reconciliation / exposure / preservation and mixed variants).
- One-echo-per-day scheduler with optional memory-flood support.
- Versioned local JSON save with atomic writes.
- Interactive CLI (`play.py`): list, open, visit, deduction, respond, reset.
- Local browser prototype (`serve.py`) with inbox, unlock actions, responses, and save/reset.
- Content validation tool and pytest suite (13 tests).
- GitHub Actions CI for tests and content validation.
- Project docs: GDD, project brief, agile implementation plan, wireframes, and a 1280x640 social preview.

[Unreleased]: https://github.com/ambujbansal/echoes/compare/v0.2.2...HEAD
[v0.2.2]: https://github.com/ambujbansal/echoes/compare/v0.2.0...v0.2.2
[v0.2.0]: https://github.com/ambujbansal/echoes/compare/v0.1.2...v0.2.0
[v0.1.2]: https://github.com/ambujbansal/echoes/releases/tag/v0.1.2
[v0.1.1]: https://github.com/ambujbansal/echoes/releases/tag/v0.1.1
[v0.1.0]: https://github.com/ambujbansal/echoes/releases/tag/v0.1.0
