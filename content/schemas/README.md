# City pack schemas and validation rules

A city pack is a directory containing two UTF-8 JSON files:

- `locations.json` — an array of location objects ([`location.schema.json`](location.schema.json)).
- `echoes.json` — an array of echo objects ([`echo.schema.json`](echo.schema.json)).

Validate a pack with the canonical validator (no extra dependencies):

```text
py tools/validate_content.py content/city-packs/pilot-city
py tools/validate_content.py examples/custom-pack
```

`validate_pack` in `src/echoes_core/content.py` is the source of truth used by the validator CLI, the Python CLI, and the web server. In addition to the per-object JSON Schema fields, it enforces pack-level rules that single-file schemas cannot express:

- Both arrays exist and are non-empty.
- Location `id`s and echo `id`s are unique across the pack; choice `id`s are unique within their echo.
- Every echo's `location_id` references a location defined in `locations.json`.
- Each echo has **exactly three choices, one per tone**: `comfort`, `confront`, and `silence` (the browser client submits responses by tone, so duplicate tones create ambiguous buttons). `day_index` and `act` are integers `>= 1` (booleans and fractional floats are rejected).
- Coordinates are finite numbers (`lat` in `[-90, 90]`, `lng` in `[-180, 180]`), `radius_m` (default `40` when omitted) is finite and `> 0`, and narrative strings (`name`, `district`, `title`, `preview`, `full_memory`, `standard_memory`, choice `text`) are non-empty.
- **`day_index` values are contiguous starting at `1`** (e.g. `1, 2, 3`, never `1, 2, 4` or `2, 3`). New saves start at `current_day_index = 1`, and completing an echo sets `current_day_index = max(current_day_index, day_index + 1)`. An echo is `available` only when its `day_index` equals `current_day_index` (or is older), so starting above day 1 or leaving a gap strands later echoes in `locked_time`.

Multiple echoes may share the same location on different days, and packs may define more locations than are referenced by current echoes. Packs with more than 15 echoes are valid content (`free_echo_limit` is a `ProgressService` setting, not a pack limit).

## Optional `pack.json` (city selector & fictional dispatch)

A pack directory may also include an optional `pack.json` ([`pack-manifest.schema.json`](pack-manifest.schema.json)). It is **not** required by `validate_pack` and is ignored by the core state machine, but `src/echoes_core/packs.py` reads it to populate the in-app city selector and the fictional phone-message journey proposal:

- `city` (string): display city name (defaults to a title-cased folder name).
- `title` (string): story/pack title shown next to the city.
- `tagline` (string): short pitch shown in the inbox home view.
- `sender` (string): who the fictional dispatch message appears to come from (default `Unknown sender`).
- `dispatch_message` (string): the phone-message text inviting the player to pretend they are in that city (defaults to a generated invitation if omitted).

Packs placed in `content/city-packs/<name>/` are discovered automatically by `echoes packs`, `echoes --pack <id-or-city-name>`, and the browser city selector. Every discovered pack must still pass `validate_pack` (invalid folders are skipped safely).

## Narrative flow fields: `clue`, `reply`, and `flags`

All three are optional so older/custom packs stay valid, and all three power the guided Play loop (`py play.py play`, browser **Play** tab, and `GET /api/flow` + `POST /api/play/open`):

- **`clue`** *(echo object, string)*: the concise deduction the player uncovers with the full memory. Shown in a "Clue uncovered" card during play and saved to the Case Notes board. Only revealed once the echo has full memory (`story` or `visit` unlock); `deduction` keeps the standard memory and does not reveal `clue`.
- **`reply`** *(choice object, string)*: the sender's in-fiction answer over the phone right after you pick that response. Falls back to a tone-specific line if omitted.
- **`flags`** *(choice object, array of strings)*: applied to `PlayerState.flags` (`state.flags[flag] = True`) when the response completes the echo, persisted in saves, and surfaced as "threads from your replies" in the flow UI (`src/echoes_core/flow.py` formats known labels and title-cases custom ones).

`POST /api/respond` also returns `reply`, `clue` (when full memory is unlocked), `token_awarded`, `flags_added`, `flags`, `completed`, `total`, `next_echo_id`, `next_echo_title`, `pack_completed`, and `ending_summary` (existing keys `ok`, `ending`, `tokens` unchanged).
