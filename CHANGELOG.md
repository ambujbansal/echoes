# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Changed

- Browser prototype keyboard focus and announcements improved in [PR #12](https://github.com/ambujbansal/echoes/pull/12) by [@YoussefChlih](https://github.com/YoussefChlih): focus moves to the echo detail heading after selection and responses, to the first enabled response choice after unlocking, echo-list focus rings sit inside the item, and toast announcements use `aria-atomic` and clear after hiding. Follow-up Firefox verification is tracked in #13.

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

[Unreleased]: https://github.com/ambujbansal/echoes/compare/v0.2.0...HEAD
[v0.2.0]: https://github.com/ambujbansal/echoes/compare/v0.1.2...v0.2.0
[v0.1.2]: https://github.com/ambujbansal/echoes/releases/tag/v0.1.2
[v0.1.1]: https://github.com/ambujbansal/echoes/releases/tag/v0.1.1
[v0.1.0]: https://github.com/ambujbansal/echoes/releases/tag/v0.1.0
