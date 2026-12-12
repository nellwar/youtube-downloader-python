<p align="center"><img src="assets/logo.png" width="110" alt="logo"></p>

# YouTube Video Downloader (Python)

A small desktop app built with **Tkinter** and **yt-dlp**. Paste a link, fetch the available qualities, pick one and download, with a live progress bar. The window never freezes because the work runs in a background thread.

![Screenshot](assets/screenshot.png)

## Features
- Lists every available video quality for the link (for example 1080p, 720p), each as **video plus audio merged into one MP4**, and an **audio-only (MP3)** option.
- Live progress bar and status text.
- Choose where to save the file.
- Clear error messages for bad links and failed downloads.

## How it works
1. **Fetch:** `yt-dlp` reads the video's metadata and returns all formats. The app keeps the best format for each resolution and builds the drop-down.
2. **Download:** the chosen quality becomes a yt-dlp format selector such as *best video up to 720p + best audio*. FFmpeg merges the two streams into one MP4, or converts the audio to MP3.
3. **Interface:** long operations run in worker threads. They never touch the widgets directly; they put small tasks in a queue that the main thread runs, which keeps Tkinter safe.

The code separates the logic (`list_choices`, `download`) from the interface (`App`), so the logic can be tested without opening a window.

## Download (Windows)
Get **YouTube-Downloader.exe** from the [latest release](https://github.com/nellwar/youtube-downloader-python/releases/latest) and double-click it. No Python needed. FFmpeg must be installed (winget install ffmpeg).

Windows may show a SmartScreen warning because the file is not code-signed; choose *More info* then *Run anyway*. You can also build it yourself:

`ash
pip install pyinstaller
pyinstaller --onefile --windowed --name YouTube-Downloader --icon assets/logo.ico --add-data "assets;assets" youtube_downloader.py
`

## Run from source
Python 3.10 or newer and FFmpeg are needed.

```bash
pip install -r requirements.txt
python youtube_downloader.py
```

On Windows, install FFmpeg (for example with `winget install ffmpeg`) and make sure `ffmpeg` is on your PATH. Recent versions of yt-dlp may also ask for a JavaScript runtime such as Deno or Node.js for some YouTube formats; see the [yt-dlp EJS guide](https://github.com/yt-dlp/yt-dlp/wiki/EJS).

## Tests
```bash
python -m unittest -v test_downloader
```
Three offline tests check the quality list, progress reporting and MP3 mode with a fake yt-dlp. Set `RUN_LIVE=1` to also run a real test that downloads a short public video both as MP4 and as MP3.

## History
The first version was written in 2025 as a single script. In December 2026 I tested it end to end and rebuilt it with Claude Code as my AI assistant: the old version downloaded **video-only** streams (no sound), crashed when it tried to show the success message (so finished downloads were reported as failed), updated widgets from a worker thread and printed a format table to the console. Those are fixed, and the logic is now separated from the interface and covered by tests.

The original 2025 script is kept unchanged in [legacy/tool_2025.py](legacy/tool_2025.py).

## Note
For personal and educational use. Respect copyright and the terms of the sites you download from.

## Tech
`Python` `Tkinter` `yt-dlp` `FFmpeg` `multithreading` `unittest`
