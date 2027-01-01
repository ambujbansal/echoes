# Mobile Web Playtest Guide

The local browser prototype is an installable progressive web app (PWA). You can play the 5-echo pilot on a phone today — no Unity build, app store, or backend required.

**What works:** Play from anywhere (no travel or GPS required) via **Story unlock** or the **Story mode** toggle, in-app **city selector** plus **fictional phone-message journey** proposals (Old Harbor pilot, Port Vesper, Ashford, custom packs, with separate saves per city), Inbox / Map / Archive, schematic map, on-demand GPS with accuracy and distance, server-enforced 40 m visit radius, demo-visit fallback, responses, tokens/endings, and local save on the host machine.

> **Simplest phone playtest:** open `http://<your-PC-IP>:8765` over LAN. It opens on the **Play** tab — tap **Start playing**, read the memory and clue, pick a reply, and tap **Next echo** until the city ends. No HTTPS, location permission, or travel is needed (Story unlock runs automatically in the Play flow). Steps 2-3 below are only needed if you specifically want to test real phone GPS visit unlocks.

**What does not work yet:** native AR, background GPS, offline gameplay (the app shell is cached, but `/api/*` needs the Python server), and iOS/Android store distribution. See `game/README.md` for the planned Unity client.

## 1. Start the server for your LAN

On the computer running the game:

```text
py serve.py --host 0.0.0.0 --port 8765
```

(Windows uses `py`; macOS/Linux use `python3`.)

Find the computer's LAN IP address:

- Windows PowerShell: `(Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -like '192.168.*' -or $_.IPAddress -like '10.*'}).IPAddress`
- macOS/Linux: `ipconfig getifaddr en0` or `hostname -I`

On the phone (same Wi-Fi), open `http://<your-PC-IP>:8765`. If it does not load, allow Python through the Windows Firewall / macOS firewall for private networks.

> Real GPS is blocked on plain `http://` LAN addresses by mobile browsers. **Story unlock** and the **demo visit** fallback work over LAN with no GPS; for real GPS visit unlocks, use step 2 (or step 3's USB loopback).

## 2. Real phone GPS over HTTPS

Browsers expose `navigator.geolocation` only in secure contexts (HTTPS or `localhost`). The easiest no-account option is a temporary HTTPS tunnel to the local server:

```text
py serve.py --host 127.0.0.1 --port 8765
```

In a second terminal, run one of:

```text
cloudflared tunnel --url http://127.0.0.1:8765
```

or

```text
ngrok http 8765
```

Open the generated `https://...` URL on the phone, then press **Use my location** on the Map tab or **Unlock with my GPS** on an echo. The browser permission prompt appears only after you tap one of those buttons.

Alternatives: deploy the static shell + proxy `/api/*` to a trusted HTTPS host, or use a self-signed certificate with a locally trusted CA on the phone (more setup). Avoid exposing port 8765 directly to the public internet — the prototype has no authentication and `/api/reset` is unauthenticated.

### USB alternative: no public tunnel and no Wi-Fi exposure (Android)

If the phone is connected to your computer by USB and you do not want to run a public tunnel or listen on LAN, use Android `adb reverse` (requires [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools) installed on the PC and USB debugging enabled on the phone):

```text
py serve.py --host 127.0.0.1 --port 8765
```

In a second terminal:

```text
adb reverse tcp:8765 tcp:8765
```

On the phone, open `http://127.0.0.1:8765` in Chrome. Traffic goes over the USB cable only (server listens on loopback only), and browsers treat `http://127.0.0.1` as a secure context, so real GPS and the service worker work without HTTPS certificates. Remove the mapping afterward with `adb reverse --remove tcp:8765`.

To test repeatable routes rather than physical walking, generate a route and drive the coordinates through desktop Chrome (`chrome://inspect` -> Inspect phone tab -> More tools -> Sensors -> Location) or a mock-location app:

```text
py tools/mock_route.py content/city-packs/pilot-city
```

Full proximity, permission, battery, and fallback checklists: [`DEVICE_TEST_HARNESS.md`](DEVICE_TEST_HARNESS.md). (Note: `adb` and a physical Android phone are not attached to the development machine at the moment, so the USB procedure is documented standard Android behavior and has not yet been executed here; the host-side route generator/replay is automated and tested.)

## 3. Install it as an app

- **Android (Chrome):** open the HTTPS URL → menu (⋮) → **Install app** / **Add to Home screen**.
- **iOS (Safari):** open the HTTPS URL → **Share** → **Add to Home Screen**.

The 192×192 and 512×512 icons and `manifest.webmanifest` are bundled with the Python package. The service worker caches only the static UI (`/`, `/styles.css`, `/app.js`, icons, manifest); `/api/*` is never cached, so progress and proximity checks remain authoritative on the server. If the local server is unreachable, the cached shell shows a clear offline notice instead of a blank screen.

## 4. Phone playtest checklist

1. **Install / open** the app over HTTPS (or LAN for demo-only play).
2. **Inbox:** select `echo_001` ("The Broken Clock"); verify the echo body and choices are readable without horizontal scrolling.
3. **Map tab:** tap **Use my location**; confirm the GPS fix shows accuracy (±m) and that pins plus the accessible location list match.
4. **GPS unlock:** stand within 40 m of a location and tap **Unlock with my GPS** (or use **Demo visit** if you are not near the coordinates). Confirm the full memory appears.
5. **Respond:** choose `comfort` / `confront` / `silence`; confirm tokens, completed count, and ending tendency update.
6. **Archive:** confirm the completed echo appears there.
7. **Permissions & fallback:** deny location permission, then confirm a clear message and that **Demo visit** still works.
8. **Offline shell:** stop the Python server, relaunch the installed app — confirm the offline notice appears; restart the server and confirm play resumes from the saved state.
9. **Reset:** use **Reset local save** to start over (saves live at `.local/save.json` on the host, not on the phone).

Report confusing UX, small-screen layout issues, or GPS accuracy findings in [Discussion #10](https://github.com/ambujbansal/echoes/discussions/10) or open an issue with your phone model, browser version, and steps to reproduce.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "Real GPS needs HTTPS" | Use step 2's tunnel (remote testers) or the USB `adb reverse` + `http://127.0.0.1:8765` method (USB-tethered phone); `http://<LAN-IP>` cannot provide geolocation on mobile. |
| Phone cannot reach `http://<PC-IP>:8765` | Same Wi-Fi? Firewall allowing Python on private networks? Server started with `--host 0.0.0.0`? |
| Location permission denied | Tap the lock/site-settings icon in the browser and allow location, or use **Demo visit**. |
| Accuracy too low / "needs ≤40 m" | Wait for a better GPS fix outdoors or use **Demo visit**; the server always enforces the radius. |
| Progress vanished after install change | The save is on the host at `.local/save.json`; make sure the same server/pack is running. |
