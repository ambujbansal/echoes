# Echoes of Yesterday

**A location-based narrative mystery where your city holds someone else's memories.**

[![CI](https://github.com/ambujbansal/echoes/actions/workflows/ci.yml/badge.svg)](https://github.com/ambujbansal/echoes/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Latest release](https://img.shields.io/github/v/release/ambujbansal/echoes)](https://github.com/ambujbansal/echoes/releases/latest)

![Echoes of Yesterday - location-based narrative mystery](docs/social_preview.png)

You inherit an old phone that receives messages from somewhere else - from 1998, from another city, from someone who isn't done talking. **You never have to leave home:** pretend you are in any of the bundled cities (or your own pack), follow a fictional phone-message dispatch to another city, and unlock every full memory from anywhere, anytime. If you *are* out in a city and want to explore its real streets, optional on-location GPS visit and deduction unlocks are still there. Every response you choose (comfort, confront, or silence) shapes how the story ends.

**Project landing page:** <https://ambujbansal.github.io/echoes/>

> **Status:** Playable local prototype (CLI + browser). Core game logic is tested and content-driven; Unity mobile client is the next build target.

<!-- status:start -->
**Current release:** [v0.2.2](https://github.com/ambujbansal/echoes/releases/tag/v0.2.2) · **Tests:** 128 passing · **Pilot pack:** 5 echoes / 5 locations · [Changelog](CHANGELOG.md)
<!-- status:end -->

## Quickstart

**Requirements:** Python 3.10+ (no external dependencies)

> **Platform note:** Windows uses `py`. On macOS or Linux, use `python3` instead of `py`.

```text
git clone https://github.com/ambujbansal/echoes.git
cd echoes
py play.py list
```

Example output:

```text
[ ] 01 echo_001 - The Broken Clock (available)
[~] 02 echo_002 - Cinema Lights (locked_time)
[~] 03 echo_003 - Bridge Steps (locked_time)
[~] 04 echo_004 - The Last Train (locked_time)
[~] 05 echo_005 - The Bench (locked_time)
---
tokens=0 completed=0 ending=preservation
```

Just want to play a whole mystery start to finish? Use the guided **play** flow (no GPS, no travel, saves after every echo, resumes automatically):

```text
py play.py play
py play.py --pack port-vesper play
```

It opens each incoming signal for you, reveals the memory and its **clue**, lets you choose your reply (1/2/3 or tone name), shows the sender's in-fiction answer over the phone, and rolls straight into the next echo until you reach the city's ending. To script a run without typing at prompts, pass `--tones comfort,confront,silence` and optionally `--limit N`.

Play an echo manually without leaving home (Story unlock - full memory, token, no GPS, no daily wait):

```text
py play.py story echo_001
py play.py respond echo_001 comfort
```

Or enable **Story mode** so the whole city's inbox opens at once, and pick any city by pack id or city name:

```text
py play.py packs
py play.py --pack port-vesper --story story pv_001
py play.py --pack port-vesper --story story pv_002
```

Prefer on-location play? `py play.py visit echo_001` (simulated visit in CLI) and deduction unlocks still work.

Run the local browser prototype (saves progress to `.local/save.json`):

```text
py serve.py --port 8765
```

Then open `http://127.0.0.1:8765`. It opens straight on the **Play** tab — press **Start playing** and follow the loop:

1. **Incoming message:** read the sender's message and imagined location.
2. **Memory & clue:** the scene unlocks by imagined journey automatically (full memory, no GPS, no daily wait) and highlights the **Clue uncovered**.
3. **Answer:** pick **Comfort**, **Confront**, or **Silence**. A chat transcript shows what you sent and the sender's reply back over the phone, any new story threads, your token, and how your ending tendency is shifting.
4. **Next echo:** one click opens the next signal immediately — you can finish an entire city in one sitting.
5. **City ending & fictional journey:** at the end of a city you get your ending, all uncovered clues, and a new **incoming phone message** from another city. Press **Follow this message to ...** to travel there in-fiction and keep playing.

Alongside it, **Case Notes** (right panel) tracks every clue you've uncovered and the threads your replies have opened. The **Inbox** tab still lets you open specific echoes, use GPS/demo visit when you're actually somewhere, or try deduction unlocks.

### Play from anywhere: cities, fictional journeys, and Story mode

The browser sidebar (and the CLI flags below) puts the pivot front and center:

- **City selector ("Play a city"):** switch between **Old Harbor** (*The Borrowed Phone*, pilot pack, 5 echoes), **Port Vesper** (*Salt Signal*, 3 echoes), **Ashford** (*Platform Zero*, 3 echoes), and `examples/custom-pack` (or any `--pack` / `--extra-pack` directory). You can also load a pack by id or city name via `--pack port-vesper` or `--pack "Port Vesper"`.
- **Fictional phone-message dispatch:** the **Incoming message** card proposes another city in-fiction (a text from an unknown number, Mara in 1998, or a station PA). Press **Follow this message to ...** to "travel" there and turn on Story mode automatically.
- **Story mode toggle:** while on, all accessible echoes lose their daily-time and day-index locks and are playable back-to-back from home. While off, the inbox shows the classic one-echo-per-day pacing - useful for on-location visits when you actually are in a city - and the **Story unlock** button still works on any echo without travel or the 24-hour wait.
- **Story unlock vs. visit vs. deduction:**
  - **Story unlock** (`py play.py story <id>` or `POST /api/unlock/story`): full memory + token, no GPS, no travel.
  - **Visit unlock** (`/api/unlock/visit`): full memory + token if physically within the location radius (or explicit demo visit). Browser location is requested only if you press a GPS button.
  - **Deduction unlock:** standard memory, no token.
- **Separate saves per city:** the initial city keeps `--save` (default `.local/save.json`); each other city writes its own `<stem>--<pack_id>.json` file next to it, so hopping between cities never wipes another city's progress.
- **More packs in the selector:** any valid pack folder placed in `content/city-packs/<name>/` appears automatically. Pass `--extra-pack path/to/pack` (repeatable) to `serve.py`/`echoes-serve` to offer other folders too.

### Play on your phone (mobile web)

The browser prototype is an installable PWA with a responsive small-screen layout and cached offline app shell:

```text
py serve.py --host 0.0.0.0 --port 8765
```

Open `http://<your-PC-IP>:8765` on the same Wi-Fi and play immediately with **Story unlock** (Story mode needs no location permission and no HTTPS). Only if you want **real GPS visit unlocks** do you need an HTTPS tunnel (`cloudflared tunnel --url http://127.0.0.1:8765`), since browsers block geolocation on plain LAN HTTP. If the phone is plugged in over USB, `adb reverse tcp:8765 tcp:8765` with `--host 127.0.0.1` also gives you a secure loopback context (`http://127.0.0.1:8765`) without any tunnel or Wi-Fi exposure. See the [mobile web playtest guide](docs/MOBILE_WEB.md) for install steps, HTTPS/USB options, and a phone checklist.

### Walkthroughs

**CLI walkthrough**

![Echoes CLI walkthrough: visit echo_001, respond with comfort, and watch tokens, completed echoes, and ending tendency update](docs/demo_walkthrough.gif)

**Browser walkthrough**

![Browser demo: unlock The Broken Clock, respond with Comfort, and see stats update](docs/demo_web.gif)

### Generate the browser walkthrough

You can regenerate the browser demo GIF locally with Playwright and FFmpeg.

#### Prerequisites

- Python and the project's virtual environment
- FFmpeg on your `PATH` (a Windows WinGet installation is also detected)
- Playwright with its Chromium browser

#### Setup

With the virtual environment activated, run these commands from the repository root:

```powershell
py -m pip install -e .
py -m pip install playwright
py -m playwright install chromium
```

#### Generate the GIF

Run the following command from the repository root:

```powershell
py tools/record_browser_demo.py
```

The script automatically starts a local Echoes server with a fresh, isolated temporary save file, records the browser walkthrough, and shuts down the server when finished. No manual server startup is required.

The script writes `docs/demo_web.gif` and keeps it within 5 MiB. An existing GIF is replaced only after a successful conversion.

Chromium runs headlessly by default. To watch the recording, add `--headed`:

```powershell
py tools/record_browser_demo.py --headed
```

Each recording starts with fresh demo progress. Your normal `.local/save.json` progress is not modified.

### Play without cloning & tooling hooks

- **Preview in the browser:** [Open the landing page](https://ambujbansal.github.io/echoes/) to inspect the walkthrough, feature overview, wireframes, and roadmap without setting up Python.
- **Local browser prototype:** `py serve.py --port 8765` starts the zero-dependency interactive UI; open `http://127.0.0.1:8765`.
- **Automation & JSON:** `py play.py list --json` (or `echoes list --json` after installing) prints a single JSON object to stdout — ideal for bots, dashboards, tests, or web integrations. Entries match each echo and its live status; the sample below is abridged to one echo:

  ```json
  {"echoes": [{"id": "echo_001", "day_index": 1, "title": "The Broken Clock", "district": "Old Quarter", "status": "available"}], "summary": {"tokens": 0, "completed": 0, "ending": "preservation"}}
  ```

### Custom city packs

Echoes supports custom city packs. A pack is a directory containing two required JSON files (plus an optional manifest):

- `locations.json` - the locations and their coordinates (kept for optional GPS visit play and the schematic map).
- `echoes.json` - the narrative echoes, including their location references and response choices.
- `pack.json` *(optional)* - metadata for the city selector and fictional phone-message dispatch: `city`, `title`, `tagline`, `sender`, and `dispatch_message` (see [`content/schemas/README.md`](content/schemas/README.md#optional-packjson-city-selector--fictional-dispatch)).

A minimal working example is available in [`examples/custom-pack/`](examples/custom-pack/). It contains one sample location and one echo, so you can use it as a starting point for your own city pack.

**1. Validate your pack**

From the repository root, run:

```powershell
py tools/validate_content.py examples/custom-pack
```

A successful validation reports the pack directory and the number of locations and echoes. Invalid packs exit with code `1` and actionable messages (never a JSON traceback). Validation checks JSON structure, unique IDs and `day_index` values, valid coordinates and positive radii, `location_id` references, non-empty narrative text, **exactly one choice per tone** (`comfort`, `confront`, `silence`), and **contiguous `day_index` values starting at 1** (required because saves advance `current_day_index` by completing the current day's echo). Full rules and reference schemas: [`content/schemas/README.md`](content/schemas/README.md). CI validates both the pilot pack and `examples/custom-pack/`.

**2. Load it with the CLI**

Pass the pack directory using `--pack`:

```powershell
py play.py --pack examples/custom-pack list
```

**3. Select it using `ECHOES_PACK`**

You can also configure the pack directory through an environment variable:

```powershell
$env:ECHOES_PACK = (Resolve-Path examples/custom-pack).Path
py play.py list
Remove-Item Env:ECHOES_PACK
```

**4. Load it in the browser prototype**

The browser server accepts the same `--pack` option:

```powershell
py serve.py --pack examples/custom-pack --port 8765
```

Then open `http://127.0.0.1:8765`.

On macOS or Linux, replace `py` with `python3` and use the equivalent shell syntax for setting environment variables.

**Creating and publishing your own pack**

Replace the example coordinates and fictional narrative with content for your own locations. Make sure you have permission to use and publish the locations, stories, images, and other assets you include.

Original contributed city-pack content is licensed under **CC BY 4.0**. Provide appropriate attribution, indicate changes where applicable, and document third-party assets and their licenses in [`ATTRIBUTION.md`](ATTRIBUTION.md).

Read the [custom pack and remix FAQ](CONTRIBUTING.md#can-i-remix-or-publish-my-own-city-pack) for more details about creating, remixing, and publishing city packs.

Wheels built from this repository bundle the three city packs (`pilot-city`, `port-vesper`, `ashford`) so city selection works out of the box. Outside the repo checkout, pass `--pack /path/to/pack` (or set `ECHOES_PACK`) to load or offer custom packs.

### Install as console commands (optional)

From inside a clone, install the prototype as an editable package to get `echoes` and `echoes-serve` on your PATH:

```text
py -m pip install -e .
echoes list
echoes-serve --port 8765
```

On macOS/Linux use `python3 -m pip install -e .`.

## What works now

- **Playable pilot slice:** sample echoes with locations, choices, and memory text.
- **Three unlock paths:** Story (imagined journey - full memory + token, no travel, no daily wait), visit (GPS-radius rule in core logic, optional), or deduction (standard memory, no token).
- **Play any city, anywhere:** in-app city selector, fictional phone-message journey proposals, Story mode (removes daily-time locks), and separate local saves per city.
- **Meaningful choices:** comfort, confront, or silence is recorded and drives ending tendency.
- **Save/resume:** local JSON save with atomic writes and versioned migration support.
- **Two interfaces:** interactive CLI (`play.py`) and local web prototype (`serve.py`).
- **Location-first browser map:** schematic map built from pack coordinates, browser geolocation with accuracy and distance, and a demo-visit fallback when permission is denied.
- **Mobile-web PWA:** responsive phone layout, installable web app manifest/icons, cached offline UI shell, and HTTPS GPS guidance ([guide](docs/MOBILE_WEB.md)).
- **Accessible by default:** skip link, visible focus rings, arrow-key echo list, `aria-live` status messages, and a text location list that mirrors every map pin.
- **Scriptable output:** `py play.py list --json` (or `echoes list --json`) prints echo status and summary as JSON for tooling.
- **Automated tests:** core rules and CLI output are covered by pytest and run in CI on every push.

## The game (design vision)

- **Core loop:** Receive echo -> Locate -> Unlock -> Respond.
- **Pacing:** One echo per day, 3-20 minute sessions, save after every step.
- **Unlock paths:** GPS visit (< 40m) gives full memory + token; deduction gives standard memory, no token.
- **Endings:** 5 endings shaped by response tone (including a secret ending for all tokens).
- **Mobile target:** Unity 2022 LTS + AR Foundation, with a non-AR fallback. See the full plan in [`docs/Echoes_Agile_Implementation_Plan.md`](docs/Echoes_Agile_Implementation_Plan.md).

## Wireframes

![Wireframe overview](docs/wireframes/00_overview.png)

More: [Inbox](docs/wireframes/01_inbox.png) · [Map](docs/wireframes/02_map.png) · [AR reveal](docs/wireframes/03_ar_reveal.png) · [Response](docs/wireframes/04_echo_response.png) · [Archive](docs/wireframes/05_archive.png) · [Paywall concept (official app only)](docs/wireframes/06_paywall.png)

## Project structure

```text
src/echoes_core/      # engine-agnostic game rules (scheduler, unlocks, tone/endings, save)
src/echoes_cli/       # CLI, local web server, and browser UI assets
content/              # content schemas and pilot city pack
examples/             # example custom city packs
tools/                # content validation, mock GPS route harness, and asset generators
docs/                 # GDD, brief, agile plan, wireframes, GitHub Pages landing page
game/                 # planned Unity client placeholder (see game/README.md)
backend/              # planned optional backend placeholder (see backend/README.md)
tests/                # pytest suite
```

The [`game/`](game/README.md) and [`backend/`](backend/README.md) folders currently contain scoped README placeholders, not buildable apps.

## Development

```text
py -m pytest -q
py tools/validate_content.py content/city-packs/pilot-city
py tools/sync_status.py --check
```

On macOS or Linux, replace `py` with `python3`. The asset generators in `tools/` need Pillow (`py -m pip install -r requirements-dev.txt`). CI also runs `py tools/sync_status.py --check` so release, test, and content counts stay aligned with `CHANGELOG.md`, pytest, and the pilot pack.

The Python core is intentionally deterministic and engine-agnostic so it can be ported to Unity C# for the mobile client.

### Mock GPS routes & device test harness

Generate a repeatable 8-point approach/departure route through any echo's location (as a table for Chrome DevTools Sensors, JSON, or timed GPX for Android mock-location apps), or replay it live against a running local server to verify in-radius unlocks and out-of-radius rejections:

```text
py tools/mock_route.py content/city-packs/pilot-city
py tools/mock_route.py content/city-packs/pilot-city --format gpx --out route.gpx
py tools/mock_route.py content/city-packs/pilot-city --replay http://127.0.0.1:8765
```

Replay against a disposable save (`py serve.py --host 127.0.0.1 --port 8765 --save .local/mock_test_save.json`) so you don't modify a real playtest save. Proximity, permission/accuracy/staleness, battery, and non-AR fallback checklists — and the current physical-device status — are in [`docs/DEVICE_TEST_HARNESS.md`](docs/DEVICE_TEST_HARNESS.md).

## Roadmap

For the high-level goals and gate criteria behind this roadmap, see [Milestones & Path Ahead](docs/MILESTONES.md).

- [x] Design docs, wireframes, agile plan
- [x] Content schema + pilot content pack
- [x] Core rules: scheduler, unlocks, tone/endings, save
- [x] Playable local prototype (CLI + browser)
- [x] v0.1.x releases: pilot slice, landing page + walkthrough, installable package, community `--json` list mode ([changelog](CHANGELOG.md))
- [x] Browser map + geolocation with accessible fallback (Phase 2)
- [x] Installable mobile-web PWA with small-screen layout and HTTPS GPS guide
- [ ] Unity project scaffold (Android/iOS)
- [ ] Native GPS location adapter + map UI
- [ ] AR memory reveal + non-AR fallback
- [ ] Full Act I (15 echoes) vertical slice

## Contributing

Contributions are welcome — especially playtesting feedback, narrative/content ideas, accessibility, and Unity/mobile work.

- Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup and licensing details.
- See [Milestones & Path Ahead](docs/MILESTONES.md) and the [Task Board](docs/TASKS.md) for the high-level plan and claimable work.
- Join [Discussions](https://github.com/ambujbansal/echoes/discussions) for roadmap conversations, playtest notes ([#10](https://github.com/ambujbansal/echoes/discussions/10)), and questions.
- Look for issues labeled [`good first issue`](https://github.com/ambujbansal/echoes/labels/good%20first%20issue) or [`help wanted`](https://github.com/ambujbansal/echoes/labels/help%20wanted).
- Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).

### Contributors & community packs

Thanks to [@Song-d-s](https://github.com/Song-d-s) for the first merged community contribution: [`--json` output for `list`](https://github.com/ambujbansal/echoes/pull/6), and to [@YoussefChlih](https://github.com/YoussefChlih) for [keyboard focus management and toast announcements](https://github.com/ambujbansal/echoes/pull/12) in the browser prototype.

Community city packs are welcome under the [remix FAQ](CONTRIBUTING.md#can-i-remix-or-publish-my-own-city-pack). Contributed packs and credits will be listed here and on the landing page as they land.

## Open-source & commercial boundary

- **Free and open-source forever in this repo:** the engine, CLI/browser/mobile-web prototype, Unity C# code added here, tools, pilot pack, and community packs stay under MIT / CC BY 4.0. There is **no paywall, IAP, ads, or entitlement check** in this repo's builds, and nothing merged here gets relicensed.
- **Separate official mobile app (M4-gated):** a future official Unity mobile product may charge a **one-time purchase** (planned at echo 15, with restore, no ads or consumables) for native mobile polish, the proprietary **60-echo official campaign**, and optional cloud sync. Those commercial campaign files and service operations live outside this repo's open license grant.
- Full policy: [Open Source + GitHub Plan](docs/OPEN_SOURCE_GITHUB_PLAN.md#target-model-decided-open-source-core--separate-official-mobile-app) and [CONTRIBUTING.md](CONTRIBUTING.md#will-my-contribution-be-put-behind-a-paywall-or-relicensed).

## License

- Code and tooling: [MIT](LICENSE)
- Original narrative content, city packs, design docs, and art: [CC BY 4.0](LICENSE-CONTENT)
- Third-party attributions: [ATTRIBUTION.md](ATTRIBUTION.md)
- Remixing or publishing a city pack? See the [custom pack & remix FAQ](CONTRIBUTING.md#can-i-remix-or-publish-my-own-city-pack).

By opening a pull request you agree your contribution is licensed under this same split (see [CONTRIBUTING.md](CONTRIBUTING.md#licensing-of-contributions)).
