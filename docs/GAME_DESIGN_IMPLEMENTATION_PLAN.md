# Echoes of Yesterday — Experience implementation plan

## Goal

Make the player feel like the keeper of an old phone and an active investigator. Preserve the immediate, no-travel story path and the optional location experience.

## Delivery 1 — Old Harbor playable slice

**Implemented in the browser prototype**

| Area | Design and behavior | Acceptance |
|---|---|---|
| Mobile layout | Collapse city, save and inbox controls behind an accessible toggle. Lead with the phone. Keep screen navigation near the bottom during scrolling. | At widths up to 720 px, Play is visible before expanded controls. Controls remain keyboard accessible. |
| Scene identity | Original amber line illustrations for the clock and cinema. Decorative art has no screen-reader announcement. | Both scenes have distinct artwork and retain readable narrative text. Other packs keep their existing presentation. |
| Dialogue | Put the spoken line above the tone label. | All three choices remain available and use existing authored text. |
| Evidence | In Cinema Lights, select two of three evidence items. Check the connection, retry on a mismatch, or skip. | Ticket plus notebook succeeds. Incorrect pairs give a hint. Skipping never blocks dialogue. |
| Consequences | In Bridge Steps, show a callback based on the clock response. Show an additional connection callback after a successful evidence match. | Each recorded clock tone produces its corresponding callback when available. |
| Reset | Clear the temporary evidence interaction when changing cities or resetting a run. | A replay starts with a fresh interaction. Existing city saves remain intact. |

The evidence interaction and its additional callback are browser-session state. Reloading clears them. Existing tone choices and their flags continue to use the existing save system. The evidence exercise is optional and does not change ending calculations.

## Delivery 2 — Persistent detective notebook

1. Define evidence records with stable IDs, source echo IDs, confirmed observations and optional inference links. Extend pack validation with actionable content messages.
2. Save discovered links and pinned questions per city. Migrate older saves with empty collections.
3. Add a notebook view grouped by person and place, with source links and spoiler-safe empty states.
4. Persist the Old Harbor connection and use it in an authored follow-up. Keep skipped and incorrect attempts recoverable.
5. Test save/reload, city switching, reset, custom packs and keyboard selection.

**Acceptance** A player can return after a restart, find the source for a clue and revisit a connection without repeating the exercise.

## Delivery 3 — Consequences and endings

1. Author a small branching table for the clock response and bridge conversation. Keep one shared route with short conditional passages.
2. Give each choice a distinct immediate reaction and a later callback. Review all three tones for equal narrative interest.
3. Build ending cards showing two actual choices, relevant evidence and a next-city dispatch.
4. Define pack-sized collection goals and rewards. Preserve existing ending logic until the new rules are explicitly designed and tested.
5. Test all tone paths and mixed outcomes against authored expectations.

**Acceptance** Players can name a decision and identify a later line it changed.

## Delivery 4 — Place and pacing

1. Add an onboarding choice between immediate story play and daily pacing. Show the next available time for daily play.
2. Refine the schematic map with district art, a clear legend and the existing list alternative. Explain location accuracy only after a player requests location.
3. Prototype an optional scene reveal for native mobile with a complete non-AR equivalent.
4. Review walkability and accessibility before adding physical locations. Keep imagined journeys available.

**Acceptance** Players can switch pacing without losing progress and can finish without granting location access.

## Verification and playtest

- Run JavaScript syntax checks and existing game-flow tests after each delivery.
- Check narrow and wide layouts, keyboard focus, text zoom and reduced motion.
- Observe 5–10 new players. Record unaided starts, correct evidence links, skips, voluntary continuation and what players believe happened.
- Compare immediate and daily pacing in separate sessions. Ask whether optional location play feels clear and comfortable.
- Review observations before committing to native art, AR or additional campaign content.

## Scope

Delivery 1 is implemented. Deliveries 2–4 are planned work. The illustrations are prototype line art. Device testing and player validation remain open.
