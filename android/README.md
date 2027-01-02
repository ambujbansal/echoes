# Echoes of Yesterday - Android (APK)

This is a lightweight Android wrapper around the Echoes browser prototype, so you can install and play the same Story/Play flow on an Android phone or emulator (including GPS visit unlocks, when you allow location).

## What it is

- A **WebView** app (`com.echoesofyesterday.app`) that loads the bundled web UI from `app/src/main/assets/web/`.
- The web UI uses `offline_api.js` (bundled) to run the same `/api/*` flow locally (no Python server required on device).
- Canonical game content is the repo's `content/` packs and the web UI in `src/echoes_cli/web/`. The Gradle task `syncWebAssets` copies them into assets before build.

## Prereqs (already detected on this machine)

- Android SDK: `C:\Users\Bansals\AppData\Local\Android\Sdk` (platform `android-34`, build-tools `34.0.0`)
- JDK: Android Studio JBR (`C:\Program Files\Android\Android Studio\jbr`) or JDK 17
- Gradle: use the local wrapper (generated below) or an installed Gradle; this workspace has Gradle 8.6 cached at `%USERPROFILE%\.gradle\wrapper\dists\...`

## Build (debug APK)

From PowerShell:

```powershell
cd android
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
$env:ANDROID_HOME = "C:\Users\Bansals\AppData\Local\Android\Sdk"
# If you don't have ./gradlew yet, generate it once (needs network the first time):
# & "$env:USERPROFILE\.gradle\wrapper\dists\gradle-8.6-bin\afr5mpiioh2wthjmwnkmdsd5w\gradle-8.6\bin\gradle.bat" wrapper
.\gradlew.bat assembleDebug
```

APK output:

- `android/app/build/outputs/apk/debug/app-debug.apk`

## Run on an emulator / device

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb devices
& $adb install -r app/build/outputs/apk/debug/app-debug.apk
```

On a real phone you can also copy `app-debug.apk` over and install it (enable "Install unknown apps").

## Notes

- **Play from anywhere** works fully offline in the APK (Story/Play flow, saves in WebView localStorage).
- **GPS visit unlock** uses the device location when you tap "Visit unlock (use GPS)"; the app prompts for location permission. Demo unlock still works without GPS.
- This wrapper keeps the repo's MIT/CC BY 4.0 boundary: it ships the open prototype/content; it is not the separate commercial official-app distribution.
