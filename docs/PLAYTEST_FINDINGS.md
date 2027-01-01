# M1 Playtest Findings & Go/No-Go Log

**Purpose:** evidence tracker for milestone M1 (Proof of the loop), owned by [#19](https://github.com/ambujbansal/echoes/issues/19). This complements the non-technical playtest prompt/form being prepared in [#15](https://github.com/ambujbansal/echoes/issues/15).

**Target:** 5–10 real-device playtesters of v0.2.2 (or newer) using [`MOBILE_WEB.md`](MOBILE_WEB.md). Do not start M2 (Unity) until a decision is recorded below.

---

## What M1 must answer

1. **Comprehension:** Can a new player receive an echo, understand the unlock paths (Story unlock vs. GPS visit vs. deduction), respond, and see their progress without explanation?
2. **Location friction & armchair mystery (pivot check):** Without leaving home (using **Story mode** / **Story unlock** in Old Harbor, Port Vesper, or Ashford), does the player still feel like they are *solving a mystery* rather than just reading a story? Would they ever bother with physical travel, and if so for what (on-location exploration, local history/learning about a city they are visiting)?
3. **City switching & fictional journey:** Do players find and use the city selector and the **Incoming message / Follow this message** dispatch on their own? Does a fictional phone message make them want to pretend they are in the other city?
4. **Emotional pull:** Does the premise make the player want the next echo, and does back-to-back Story pacing help or hurt that pull compared with one-echo-per-day?
5. **Privacy comfort:** If offered optional GPS on-location mode, are they comfortable granting location access for this kind of game? (Story mode requires no location permission.)

## Go / no-go rule for M2

| Outcome | Evidence | Next move |
|---|---|---|
| **Proceed to M2** | Most testers (target ≥ 4 of 5–10) finish the 5-echo loop using demo visit or real GPS, find the premise intriguing, want to continue, and no privacy/clarity blocker is repeated | Open/claim #4 (Unity scaffold) and #20 (device harness); begin C# port |
| **Adjust the loop first** | Drop-off is concentrated in explainable friction (HTTPS setup, permissions, onboarding, daily pacing) rather than the story | Fix the browser prototype and docs, then re-run a short playtest round before Unity |
| **Rethink / pivot** | Players finish easily but don't care about the story, won't travel, or reject location sharing | Revisit premise and format before spending time on a native client |

---

## Recruitment copy (share as-is)

> I'm building an open-source location-based mystery called **Echoes of Yesterday** — you inherit an old phone that receives messages from 1998 tied to places in your city. The 5-echo prototype is playable on your phone right now (no install from a store; it opens in your browser and can be added to your home screen).
>
> Preview: https://ambujbansal.github.io/echoes/
> Phone setup: https://github.com/ambujbansal/echoes/blob/main/docs/MOBILE_WEB.md
> Feedback form / Discussion: https://github.com/ambujbansal/echoes/discussions/10
>
> If you try it, I'd love 5 minutes of honest feedback: where you got stuck, whether the GPS or demo visit worked, whether the story made you want echo 6, and anything that felt like a chore. No pressure to finish all five — stopping points are the most useful data.

*Prerequisite for real GPS for remote testers: an HTTPS URL for the local server (e.g. `cloudflared tunnel --url http://127.0.0.1:8765` run by the person hosting the server); plain LAN HTTP supports demo visit only. For **your own phone connected to your computer by USB**, no tunnel or LAN exposure is needed: run `py serve.py --host 127.0.0.1 --port 8765` and `adb reverse tcp:8765 tcp:8765`, then open `http://127.0.0.1:8765` (loopback is a secure context). Repeatable simulated GPS coordinates/routes are available from `py tools/mock_route.py` — see [`DEVICE_TEST_HARNESS.md`](DEVICE_TEST_HARNESS.md).*

---

## Results table

Fill one row per playtester. Keep quotes verbatim; note the exact step where someone stopped.

| # | Device / browser | GPS mode (HTTPS / USB loopback / mock route / demo) | Echoes completed | Where they stopped | Accuracy / friction notes | Wants echo 6? | Verbatim highlight |
|---|---|---|---|---|---|---|---|
| 1 | | | | | | | |
| 2 | | | | | | | |
| 3 | | | | | | | |
| 4 | | | | | | | |
| 5 | | | | | | | |
| 6 | | | | | | | |
| 7 | | | | | | | |
| 8 | | | | | | | |
| 9 | | | | | | | |
| 10 | | | | | | | |

**Recurring friction themes:** _(fill as reports arrive)_

**Positive signals:** _(fill as reports arrive)_

---

## Decision log

| Date | Reports collected | Decision (proceed / adjust / rethink) | Evidence & reasoning | Owner |
|---|---|---|---|---|
| | | | | |

---

## Related

- [Milestones & Path Ahead](MILESTONES.md) — M1 gate definition
- [Task Board](TASKS.md) — #19 (this tracker), #15 (playtest kit), #13 (Firefox verification)
- [Mobile Web Playtest Guide](MOBILE_WEB.md) — setup and phone checklist
- [Discussion #10](https://github.com/ambujbansal/echoes/discussions/10) — playtest notes and early feedback
