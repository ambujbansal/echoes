# Contributing

Thanks for your interest in Echoes of Yesterday.

## Current status

The project has a playable local prototype (Python CLI + browser) with tested, content-driven core rules. The mobile client will be built in Unity (C#); the Python core is the reference implementation.

## Development setup

> **Platform note:** Windows uses `py`. On macOS or Linux, use `python3` instead of `py`.

```text
git clone https://github.com/ambujbansal/echoes.git
cd echoes
py -m pytest -q
py tools/validate_content.py content/city-packs/pilot-city
py tools/sync_status.py --check
```

Optional editable install for the `echoes` and `echoes-serve` commands:

```text
py -m pip install -e .
echoes list --json
echoes-serve --port 8765
```
## Developer Certificate of Origin (DCO)

All commits must include a `Signed-off-by:` trailer certifying that you have the right to submit the contribution under the project's licensing terms (see [DCO 1.1](https://developercertificate.org/)). Because `echoes` uses split licensing (`MIT` for code/tooling and `CC BY 4.0` for narrative/content/design docs, as noted in `## Licensing of contributions` above), signing off confirms you have the right to contribute under the applicable license.

Commit with `-s` to add the trailer automatically:

```bash
git commit -s -m "Your commit message"
```

## Licensing of contributions

By opening a pull request you agree that code and tooling contributions (for example `src/`, `tools/`, `play.py`, `serve.py`, and future Unity C# scripts) are licensed under MIT ([`LICENSE`](LICENSE)), while narrative, city-pack content, design documents, and original visual assets are licensed under CC BY 4.0 ([`LICENSE-CONTENT`](LICENSE-CONTENT)); third-party assets remain under their own licenses listed in [`ATTRIBUTION.md`](ATTRIBUTION.md).

### Can I remix or publish my own city pack?

Yes. Original narrative content, city-pack JSON under `content/`, design docs, and original visual assets are licensed under **CC BY 4.0**, so you can remix, adapt, and share them (including commercially) as long as you give appropriate credit and indicate changes. Code, tooling, and future Unity C# scripts are **MIT**. Third-party assets keep their own licenses in [`ATTRIBUTION.md`](ATTRIBUTION.md) - please only commit assets you have the right to redistribute. If you contribute a new pack or narrative text, you agree it is licensed under CC BY 4.0 unless clearly marked otherwise.

## Guidelines

- Keep core gameplay logic deterministic and testable.
- Add/update tests for domain rules (scheduler, tone, endings, unlocks, save migrations).
- Validate content changes with `tools/validate_content.py`.
- Do not commit secrets, signing keys, or proprietary assets.
- For UI changes, include screenshots/wireframe updates.

## Issues and help requests

- Use GitHub issue forms for bugs/features/help requests. Questions and playtest notes fit best in [Discussions](https://github.com/ambujbansal/echoes/discussions).
- To claim a `help wanted` / `good first issue`, comment with a short plan (smallest slice, exact verification commands, ETA). Maintainers assign after the plan is confirmed to avoid duplicate work.
- Default: one active starter assignment per person. If you need to step back, leave a comment so the issue can be reassigned.
- A lightweight local triage summary is available via `py tools/triage_report.py` (read-only; uses your local `git credential fill` GitHub auth).

## Pull requests

- Create a focused branch (`feat/...`, `fix/...`, `content/...`, `docs/...`).
- Link the issue (e.g. `Closes #11`) and include acceptance criteria / test evidence.
- Keep PRs small and reviewable. Use the PR template checklist.
- Before opening/merging, run the relevant checks:

```text
py -m pytest -q
py tools/validate_content.py content/city-packs/pilot-city
py tools/sync_status.py --check
```

For browser/UI changes, also run `node --check src/echoes_cli/web/app.js` and include a quick manual smoke note (browser + steps). CI runs tests/validation/status checks on PRs.
