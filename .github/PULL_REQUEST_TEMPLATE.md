## Summary

<!-- What does this change do? Link the issue it closes/fixes (e.g. Closes #12). -->

## Type

- [ ] Bug fix
- [ ] Feature / UX
- [ ] Content / city pack
- [ ] Docs / tooling
- [ ] Refactor / tests

## How to verify

<!-- Paste the exact commands you ran and the result. -->

```text
py -m pytest -q
py tools/validate_content.py content/city-packs/pilot-city
py tools/sync_status.py --check
```

Other checks (if relevant): `node --check src/echoes_cli/web/app.js`, browser smoke steps, screenshots/GIF.

## Checklist

- [ ] I read `CONTRIBUTING.md` and kept the PR focused/small.
- [ ] Tests pass locally (or I explained why not applicable).
- [ ] I updated docs/changelog/status blocks if behavior or counts changed (`py tools/sync_status.py --write`).
- [ ] No secrets, personal data, or unlicensed third-party assets included.
- [ ] For UI changes, I included screenshots/GIF and noted browser(s) tested.
- [ ] For content changes, I ran `py tools/validate_content.py <pack>` and noted license/attribution.
