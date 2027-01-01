
import argparse
import os
import shutil
import subprocess
import tempfile
import socket
import time
import urllib.request
import sys
from pathlib import Path
from typing import NamedTuple

from playwright.sync_api import expect, sync_playwright
from contextlib import contextmanager


ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_GIF = ROOT_DIR / "docs" / "demo_web.gif"
VIDEO_DIR = ROOT_DIR / "artifacts" / "videos"

MAX_GIF_SIZE = 5 * 1024 * 1024
FFMPEG_TIMEOUT_SECONDS = 300


@contextmanager
def start_demo_server():
    """Start Echoes with an isolated temporary save directory."""

    with tempfile.TemporaryDirectory(prefix="echoes-demo-") as temp_dir:
        save_path = Path(temp_dir) / "save.json"

        # Find an available local port.
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        base_url = f"http://127.0.0.1:{port}"

        command = [
            sys.executable,
            str(ROOT_DIR / "serve.py"),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--save",
            str(save_path),
        ]

        server = subprocess.Popen(
            command,
            cwd=ROOT_DIR,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

        try:
            # Wait until the server becomes ready.
            deadline = time.monotonic() + 15

            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError(
                        "Echoes server exited before becoming ready."
                    )

                try:
                    with urllib.request.urlopen(
                        f"{base_url}/api/health",
                        timeout=1,
                    ) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError(
                    "Echoes server did not become ready within 15 seconds."
                )

            yield base_url

        finally:
            server.terminate()

            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()



class GifPreset(NamedTuple):
    """Quality settings for one conversion attempt."""

    fps: int
    max_width: int
    colors: int


# Ordered from best quality to smallest output.
PRESETS = (
    GifPreset(fps=10, max_width=900, colors=128),
    GifPreset(fps=8, max_width=800, colors=96),
    GifPreset(fps=8, max_width=640, colors=64),
)


def find_ffmpeg() -> str:
    """Find FFmpeg on PATH, with a Windows WinGet fallback."""
    executable = shutil.which("ffmpeg")

    if executable:
        return executable

    local_app_data = os.environ.get("LOCALAPPDATA")

    if local_app_data:
        packages = (
            Path(local_app_data)
            / "Microsoft"
            / "WinGet"
            / "Packages"
        )

        matches = list(
            packages.glob(
                "Gyan.FFmpeg.Essentials_*/"
                "ffmpeg-*-essentials_build/"
                "bin/ffmpeg.exe"
            )
        )

        if matches:
            return str(matches[0])

    raise FileNotFoundError(
        "FFmpeg was not found. Install FFmpeg and ensure "
        "its executable is available on PATH."
    )


def _build_command(
    ffmpeg: str,
    source: Path,
    target: Path,
    preset: GifPreset,
) -> list[str]:
    """Build the FFmpeg command for a single preset."""
    filters = (
        f"[0:v]fps={preset.fps},"
        f"scale='min({preset.max_width},iw)':-1:flags=lanczos,"
        "split[s0][s1];"
        f"[s0]palettegen=max_colors={preset.colors}[p];"
        "[s1][p]paletteuse=dither=bayer:bayer_scale=5"
    )

    return [
        ffmpeg,
        "-nostdin",
        "-loglevel", "error",
        "-y",
        "-i", str(source),
        "-filter_complex", filters,
        "-loop", "0",
        str(target),
    ]


def convert_to_gif(
    ffmpeg: str,
    video_path: Path,
    output_path: Path,
    max_size: int,
) -> None:
    """Convert a WebM video into a GIF no larger than max_size bytes.

    The existing output is replaced only by a successful conversion.

    Raises:
        FileNotFoundError: If the video or FFmpeg is missing.
        subprocess.CalledProcessError: If FFmpeg fails.
        subprocess.TimeoutExpired: If FFmpeg runs too long.
        RuntimeError: If there is no output or every preset is too large.
    """
    if not video_path.is_file():
        raise FileNotFoundError(f"Video not found: {video_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix="echoes-gif-",
        dir=output_path.parent,
    ) as temporary_directory:
        temporary_gif = Path(temporary_directory) / "demo.gif"

        for preset in PRESETS:
            print(f"Converting with {preset}")

            subprocess.run(
                _build_command(ffmpeg, video_path, temporary_gif, preset),
                check=True,
                timeout=FFMPEG_TIMEOUT_SECONDS,
            )

            if (
                not temporary_gif.is_file()
                or temporary_gif.stat().st_size == 0
            ):
                raise RuntimeError("FFmpeg produced no output.")

            size = temporary_gif.stat().st_size
            print(f"GIF size: {size / 1024**2:.2f} MiB")

            if size <= max_size:
                temporary_gif.replace(output_path)
                return

    raise RuntimeError(
        f"All {len(PRESETS)} presets exceeded "
        f"{max_size / 1024**2:.2f} MiB. "
        "Shorten the recording or add a smaller preset."
    )


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Record the Echoes browser demonstration."
    )

    parser.add_argument(
        "--headed",
        action="store_true",
        help="Show the Chromium browser while recording.",
    )

    return parser.parse_args()


def main() -> None:
    """Record the complete Echoes browser demonstration."""
    args = parse_args()

    ffmpeg = find_ffmpeg()

    print(f"Using FFmpeg: {ffmpeg}")

    VIDEO_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    with (
        start_demo_server() as base_url,
        tempfile.TemporaryDirectory(
            prefix="echoes-",
            dir=VIDEO_DIR,
        ) as temporary_directory,
    ):

        with sync_playwright() as playwright:

            browser = playwright.chromium.launch(
                headless=not args.headed
            )

            context = browser.new_context(
                viewport={
                    "width": 1440,
                    "height": 900,
                },
                record_video_dir=temporary_directory,
                record_video_size={
                    "width": 1440,
                    "height": 900,
                },
            )

            page = context.new_page()
            video = page.video

            try:
                # 1. Open Echoes.
                page.goto(
                    base_url,
                    wait_until="domcontentloaded",
                )

                expect(
                    page.get_by_role(
                        "heading",
                        name="Echoes of Yesterday",
                    )
                ).to_be_visible()

                print("1. Application loaded.")
                page.wait_for_timeout(1800)

                # 2. Select The Broken Clock.
                broken_clock = page.locator(
                    '#echoList .echo-item[data-id="echo_001"]'
                )

                broken_clock.click()

                expect(
                    broken_clock
                ).to_have_attribute(
                    "aria-pressed",
                    "true",
                )

                print("2. The Broken Clock selected.")
                page.wait_for_timeout(1800)

                # 3. Unlock using demo visit.
                visit_button = page.locator("#visitBtn")

                expect(visit_button).to_be_enabled()

                visit_button.click()

                expect(
                    page.locator("#screenContent")
                ).to_contain_text("Unlocked by visit.")

                print("3. Echo unlocked.")
                page.wait_for_timeout(1800)

                # 4. Respond with Comfort.
                comfort_button = page.locator(
                    '#detailContent .choice[data-tone="comfort"]'
                )

                expect(comfort_button).to_be_enabled()

                comfort_button.click()

                print("4. Comfort response submitted.")
                page.wait_for_timeout(1800)

                # 5. Verify final statistics.
                stats = page.locator("#stats .stat")

                expect(
                    stats.nth(0).locator(".value")
                ).to_have_text("1")

                expect(
                    stats.nth(1).locator(".value")
                ).to_have_text("1")

                expect(
                    stats.nth(2).locator(".value")
                ).to_have_text("reconciliation")

                expect(
                    page.locator("#detailContent")
                ).to_contain_text("Completed")

                print("5. Final statistics verified.")

                page.wait_for_timeout(2500)

                print("Browser recording completed.")

            finally:
                # Closing the context finalizes the WebM recording.
                context.close()
                browser.close()

            video_path = Path(video.path())

        print(f"Raw recording: {video_path}")

        convert_to_gif(
            ffmpeg,
            video_path,
            OUTPUT_GIF,
            MAX_GIF_SIZE,
        )

    final_size = OUTPUT_GIF.stat().st_size

    print("\nSUCCESS: Browser demonstration created.")
    print(f"Output: {OUTPUT_GIF}")
    print(f"Size: {final_size / 1024**2:.2f} MiB")

if __name__ == "__main__":
    main()