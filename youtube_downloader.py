"""YouTube Video Downloader: a small Tkinter desktop tool built on yt-dlp.

Paste a link, fetch the available qualities, pick one and download.
Downloads run in a background thread so the window never freezes.
"""

import os
import queue
import shutil
import sys
import threading
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox, ttk
from typing import Callable

import yt_dlp

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ICON_PATH = os.path.join(APP_DIR, "assets", "logo.ico")


@dataclass(frozen=True)
class Choice:
    """One entry in the quality drop-down."""

    label: str
    selector: str
    audio_only: bool = False


def bundled_ffmpeg() -> str | None:
    """Path of the FFmpeg that is packed inside the Windows .exe (None when running from source)."""
    base = getattr(sys, "_MEIPASS", None)
    path = os.path.join(base, "ffmpeg", "ffmpeg.exe") if base else ""
    return path if os.path.exists(path) else None


def list_choices(url: str) -> list[Choice]:
    """Ask yt-dlp for the formats of `url` and turn them into drop-down choices."""
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True}) as ydl:
        info = ydl.extract_info(url, download=False)

    best_by_height: dict[int, dict] = {}
    for fmt in info.get("formats", []):
        height = fmt.get("height")
        if fmt.get("vcodec") in (None, "none") or not height:
            continue
        current = best_by_height.get(height)
        if current is None or (fmt.get("tbr") or 0) > (current.get("tbr") or 0):
            best_by_height[height] = fmt

    choices = []
    for height in sorted(best_by_height, reverse=True):
        fps = best_by_height[height].get("fps")
        label = f"{height}p" + (f" ({int(fps)} fps)" if fps else "")
        selector = (
            f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]"
            f"/bestvideo[height<={height}]+bestaudio/best[height<={height}]"
        )
        choices.append(Choice(label + " video + audio", selector))
    choices.append(Choice("Audio only (MP3)", "bestaudio/best", audio_only=True))
    return choices


def download(url: str, folder: str, choice: Choice, on_progress: Callable[[float], None]) -> str:
    """Download `url` with the chosen quality into `folder` and return the final file path."""

    def hook(data: dict) -> None:
        if data.get("status") != "downloading":
            return
        total = data.get("total_bytes") or data.get("total_bytes_estimate")
        if total:
            on_progress(min(100.0, data.get("downloaded_bytes", 0) * 100 / total))

    options = {
        "format": choice.selector,
        "outtmpl": os.path.join(folder, "%(title)s.%(ext)s"),
        "progress_hooks": [hook],
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
    }
    if bundled_ffmpeg():
        options["ffmpeg_location"] = bundled_ffmpeg()
    if choice.audio_only:
        options["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
    return info["requested_downloads"][0]["filepath"]


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.choices: list[Choice] = []
        self.ui_calls: queue.Queue = queue.Queue()

        root.title("YouTube Video Downloader")
        root.resizable(False, False)
        root.geometry("560x330")
        try:
            root.iconbitmap(ICON_PATH)
        except tk.TclError:
            pass

        tk.Label(root, text="YouTube link:").pack(pady=(14, 2))
        self.url_entry = tk.Entry(root, width=64)
        self.url_entry.pack(pady=2)
        self.fetch_button = tk.Button(root, text="Fetch qualities", command=self.fetch)
        self.fetch_button.pack(pady=8)

        tk.Label(root, text="Quality:").pack()
        self.quality = ttk.Combobox(root, state="readonly", width=44)
        self.quality.pack(pady=4)
        self.download_button = tk.Button(root, text="Download", command=self.start_download, state="disabled")
        self.download_button.pack(pady=10)

        self.status = tk.Label(root, text="Paste a link to begin.", fg="#1a56db")
        self.status.pack(pady=4)
        self.progress = tk.DoubleVar()
        ttk.Progressbar(root, variable=self.progress, maximum=100, length=460).pack(pady=8)

        self.root.after(100, self.drain_ui_calls)

    def ui(self, call: Callable[[], None]) -> None:
        """Worker threads never touch widgets directly; they queue the change for the main thread."""
        self.ui_calls.put(call)

    def drain_ui_calls(self) -> None:
        while not self.ui_calls.empty():
            self.ui_calls.get()()
        self.root.after(100, self.drain_ui_calls)

    def set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        self.fetch_button.config(state=state)
        self.download_button.config(state="disabled" if busy or not self.choices else "normal")

    def fetch(self) -> None:
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a YouTube link.")
            return
        self.status.config(text="Fetching video information...")
        self.set_busy(True)
        threading.Thread(target=self._fetch_worker, args=(url,), daemon=True).start()

    def _fetch_worker(self, url: str) -> None:
        try:
            choices = list_choices(url)
        except Exception as error:
            self.ui(lambda: self._fetch_failed(error))
            return
        self.ui(lambda: self._fetch_done(choices))

    def _fetch_done(self, choices: list[Choice]) -> None:
        self.choices = choices
        self.quality["values"] = [choice.label for choice in choices]
        self.quality.current(0)
        self.status.config(text="Qualities loaded. Pick one and press Download.")
        self.set_busy(False)

    def _fetch_failed(self, error: Exception) -> None:
        self.choices = []
        self.quality["values"] = []
        self.status.config(text="Could not read this link.")
        self.set_busy(False)
        messagebox.showerror("Error", f"Failed to fetch qualities:\n{error}")

    def start_download(self) -> None:
        index = self.quality.current()
        if index < 0:
            messagebox.showerror("Error", "Please choose a quality.")
            return
        folder = filedialog.askdirectory(title="Save to...")
        if not folder:
            return
        if bundled_ffmpeg() is None and shutil.which("ffmpeg") is None:
            messagebox.showwarning("FFmpeg missing", "FFmpeg is needed to merge video and audio or to make MP3 files.")
        self.progress.set(0)
        self.status.config(text="Starting download...")
        self.set_busy(True)
        threading.Thread(
            target=self._download_worker, args=(self.url_entry.get().strip(), folder, self.choices[index]), daemon=True
        ).start()

    def _download_worker(self, url: str, folder: str, choice: Choice) -> None:
        def on_progress(percent: float) -> None:
            self.ui(lambda: (self.progress.set(percent), self.status.config(text=f"Downloading: {percent:.0f}%")))

        try:
            path = download(url, folder, choice, on_progress)
        except Exception as error:
            self.ui(lambda: self._download_failed(error))
            return
        self.ui(lambda: self._download_done(path))

    def _download_done(self, path: str) -> None:
        self.progress.set(100)
        self.status.config(text="Download completed.")
        self.set_busy(False)
        messagebox.showinfo("Done", f"Saved to:\n{path}")

    def _download_failed(self, error: Exception) -> None:
        self.progress.set(0)
        self.status.config(text="Download failed.")
        self.set_busy(False)
        messagebox.showerror("Error", f"Download failed:\n{error}")


def self_test(url: str, report_path: str, folder: str | None = None) -> None:
    """Used to check a built .exe: fetch the qualities of `url`, optionally download a video and an MP3, and write a report."""
    try:
        choices = list_choices(url)
        lines = ["OK"] + [choice.label for choice in choices]
        if folder:
            for choice in (choices[0], choices[-1]):
                lines.append("saved: " + download(url, folder, choice, lambda percent: None))
        text = "\n".join(lines)
    except Exception as error:
        text = f"FAILED: {error}"
    with open(report_path, "w", encoding="utf-8") as report:
        report.write(text)


def main() -> None:
    if len(sys.argv) in (4, 5) and sys.argv[1] == "--selftest":
        self_test(*sys.argv[2:])
        return
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
