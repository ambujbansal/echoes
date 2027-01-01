# Echoes of Yesterday — Experience specification and design review

## Product snapshot

An asynchronous-feeling narrative mystery played through an inherited phone. Messages point to places and memories; the player chooses how to respond. The browser supports an imagined journey from anywhere, with optional physical visits. The current playable experience is a local browser/CLI prototype. Unity, AR and a full campaign remain future work.

The design promise is **being trusted with someone else's past**. The strongest moment is the sender answering a choice in character. The main opportunity is to make the player assemble a mystery from evidence as well as read it.

## Current experience specification

### Core loop

1. Enter Play and see the next sender preview, city, imagined place and progress.
2. Start or continue. Guided play automatically opens the next memory through Story unlock.
3. Read the message, location, full memory and highlighted clue.
4. Choose Comfort, Confront or Silence using the actual line shown on each button.
5. Read the sent line and the sender's authored reply. See token, clue and thread feedback plus ending tendency.
6. Continue to the next echo. At city completion, review the ending and clues, follow a fictional dispatch to another city, or replay after confirming a reset.

### Screens and navigation

| Surface | Current behavior |
|---|---|
| Play | Guided start, scene, outcome and city ending. A primary action advances each stage. |
| Inbox | Select individual echoes; inspect status, memory and available unlock actions, then respond. |
| Map | Schematic pins and equivalent selectable location list; optional location request and approximate player marker. |
| Archive | Completed echoes, token count and ending summary; select an echo to inspect it. |
| Case Notes | Play-side panel lists clues, reply threads, progress and ending tendency. |
| City controls | City selector, fictional dispatch and Story mode toggle. Separate local saves per city. |

Desktop uses a sidebar, phone-shaped screen and detail panel. The responsive layout stacks content on narrow screens and makes the sidebar echo list horizontally scrollable. The palette uses charcoal and brown surfaces, amber emphasis, muted cream text, green completion and blue player location. Existing accessibility features include skip navigation, visible focus, keyboard-selectable lists, live status messages and reduced-motion styling for toast transitions.

### Rules

| Mechanic | Current rule |
|---|---|
| Story unlock | Full memory and clue; token on completion. No travel or daily wait. |
| Visit unlock | Full memory and clue; token on completion. Requires being within the location radius or an explicit demo visit. |
| Deduction unlock | Standard memory and no token. The current UI offers an unlock button without an evidence puzzle. |
| Pacing | Story mode removes daily locks. Classic inbox pacing uses a 24-hour interval and day order. Guided Story play bypasses the wait. |
| Choices | One choice per tone per echo. Completion records tone and authored flags. Replies are authored per choice, with a fallback if omitted. |
| Endings | Dominant tone gives reconciliation, exposure or preservation. Equal two-tone combinations can produce mixed endings. Ties favor comfort, then confront, then silence. |
| Collection | Story/visit completions award one token per echo. The core secret ending currently requires 60 tokens, beyond the bundled packs. |
| Persistence | Local progress saves per city; replay resets that city's save. |

### Available content

| City | Story | Echoes | Identity |
|---|---|---:|---|
| Old Harbor | The Borrowed Phone | 5 | Mara, 1998, clock tower, cinema ticket, bridge note and train. |
| Port Vesper | Salt Signal | 3 | Ferry, lighthouse and arcade signals. |
| Ashford | Platform Zero | 3 | Snowbound rail town, station voice and mysterious key. |

Additional city packs can supply locations, echoes and dispatch metadata. These bundled stories are short slices. The original 15-echo and 60-echo plans should be treated as future scope.

## Design assessment

**What works**

- A clear premise and familiar messaging interaction make the first action understandable.
- The imagined journey removes travel friction and allows immediate narrative consumption.
- Choice-specific replies make the sender feel present. Distinct places offer memorable visual anchors.
- Case Notes and the archive give players a durable record of discoveries.

**What needs attention**

- Clues are delivered explicitly after each memory. Players can finish without connecting evidence, so the mystery risks feeling like a reading sequence.
- Tone labels and live ending tendency can encourage optimization before players understand the human stakes.
- Many surfaces repeat progress, unlock explanations and city controls. On mobile, the main story can sit below a long sidebar.
- The aesthetic currently relies on panels, typography and color. Place identity and the old phone's material character have limited visual expression.
- Flags are recorded and displayed, but the bundled sequence largely advances through fixed scenes. A stronger causal payoff would make choices feel consequential.
- The secret threshold cannot be reached in bundled packs. Daily pacing and instant play also need clearer player-facing framing.

## Proposed improvements

### Priority 1 — strengthen the first session

1. **Make the phone the primary surface.** On narrow screens show the current message and one prominent next action first. Move city selection, reset and alternate views into a secondary menu. Keep a compact progress indicator near the title.
2. **Give each scene a visual anchor.** Start with an illustrated clock face, cinema marquee or ticket silhouette. Use a consistent warm amber palette, restrained grain and readable text on solid surfaces. Provide reduced-motion alternatives for any signal animation.
3. **Teach through the first echo.** Introduce the phone, explain that replies are permanent for the current run, and show where the clue is saved. Keep GPS optional and ask only when the player selects location play.
4. **Make replies legible as intentions.** Lead with the actual dialogue and use tone as a secondary label. Show the sender's response before revealing a short consequence. Offer a brief pause before advancing.

### Priority 2 — add detective play

5. **Connect two clues.** After the cinema, let players link the ticket to Tomas's notebook. Present two or three evidence cards and allow a retry or a hint. A correct link adds a short authored inference and opens a follow-up message. Keep the main story accessible if skipped.
6. **Turn Case Notes into a usable notebook.** Group evidence by person and place, mark source echoes, and let players pin a question. Distinguish confirmed facts from interpretations. Avoid revealing future titles or clues unless intentionally teased.
7. **Pay off earlier choices.** For the bridge scene, vary one line based on the clock response flag. At the ending, show two specific decisions and their consequences. Start with small authored variations to keep content scope manageable.

### Priority 3 — enrich return and place play

8. **Clarify pacing.** Offer an immediate Story journey or an optional daily chapter schedule with a next-available time. Preserve progress when switching. Avoid implying that travel is necessary.
9. **Improve location discovery.** Show distance and accuracy when requested, explain the radius, and offer a clear imagined-journey alternative. Use schematic district art and accessible list equivalents. For future AR, provide a full non-AR reveal.
10. **Add satisfying closure.** Show an ending card with the player's key choices, collected evidence and a preview of the next city. Define achievable collection rewards per pack before advertising a secret ending.

## Suggested first vertical slice

Build Old Harbor's first two echoes with a mobile-first Play screen, two illustrated scene assets, one evidence connection and one conditional reply. Retain existing save behavior and all three tones. Test keyboard navigation, text zoom, reduced motion and a narrow viewport. Keep the original linear path available while testing the evidence interaction.

## Playtest plan

Observe 5–10 new players without explaining the controls. Record whether they start unaided, identify the clue, understand each reply, find the next action and voluntarily continue. Ask what they think happened and which evidence supports it. Compare immediate and daily pacing separately. For optional visits, ask whether location access felt necessary and whether the fallback was clear. These are proposed measures; the existing playtest log has no completed results.

## Source and scope

Based on the README, browser HTML/CSS and rendered flow definitions, core progression and tone rules, bundled city content, and the milestone and playtest documents. This is a source-based design review. Visual quality and usability recommendations still need validation on actual devices and with players.
