"""Tests for the downloader. Offline by default; set RUN_LIVE=1 to also hit YouTube."""

import os
import tempfile
import unittest
from unittest import mock

import youtube_downloader as yd

FAKE_INFO = {
    "formats": [
        {"vcodec": "none", "acodec": "mp4a", "height": None},
        {"vcodec": "avc1", "height": 360, "fps": 30, "tbr": 500},
        {"vcodec": "avc1", "height": 360, "fps": 30, "tbr": 900},
        {"vcodec": "avc1", "height": 1080, "fps": 60, "tbr": 4000},
        {"vcodec": "avc1", "height": 720, "fps": None, "tbr": 2000},
    ]
}


class FakeYDL:
    """Stands in for yt_dlp.YoutubeDL so no network is needed."""

    last_options: dict = {}

    def __init__(self, options):
        FakeYDL.last_options = options

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def extract_info(self, url, download=True):
        if not download:
            return FAKE_INFO
        for hook in FakeYDL.last_options["progress_hooks"]:
            hook({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 200})
            hook({"status": "finished"})
        return {"requested_downloads": [{"filepath": "C:/out/video.mp4"}]}


class OfflineTests(unittest.TestCase):
    def test_choices_are_sorted_and_end_with_audio(self):
        with mock.patch.object(yd.yt_dlp, "YoutubeDL", FakeYDL):
            choices = yd.list_choices("https://example.test/video")
        self.assertEqual([c.label for c in choices][:3], ["1080p (60 fps) video + audio", "720p video + audio", "360p (30 fps) video + audio"])
        self.assertTrue(choices[-1].audio_only)
        self.assertIn("bestaudio", choices[0].selector)

    def test_download_reports_progress_and_returns_path(self):
        seen = []
        with mock.patch.object(yd.yt_dlp, "YoutubeDL", FakeYDL):
            path = yd.download("https://example.test/v", "C:/out", yd.Choice("720p", "best"), seen.append)
        self.assertEqual(path, "C:/out/video.mp4")
        self.assertEqual(seen, [25.0])
        self.assertNotIn("postprocessors", FakeYDL.last_options)

    def test_audio_only_asks_for_mp3(self):
        with mock.patch.object(yd.yt_dlp, "YoutubeDL", FakeYDL):
            yd.download("https://example.test/v", "C:/out", yd.Choice("Audio", "bestaudio/best", True), lambda p: None)
        self.assertEqual(FakeYDL.last_options["postprocessors"][0]["preferredcodec"], "mp3")


@unittest.skipUnless(os.environ.get("RUN_LIVE") == "1", "set RUN_LIVE=1 to test against YouTube")
class LiveTests(unittest.TestCase):
    URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw"

    def test_fetch_and_download_video_and_audio(self):
        choices = yd.list_choices(self.URL)
        self.assertGreaterEqual(len(choices), 2)
        with tempfile.TemporaryDirectory() as folder:
            video = yd.download(self.URL, folder, choices[0], lambda p: None)
            self.assertTrue(os.path.getsize(video) > 10_000)
            self.assertTrue(video.endswith(".mp4"))
            audio = yd.download(self.URL, folder, choices[-1], lambda p: None)
            self.assertTrue(audio.endswith(".mp3") and os.path.getsize(audio) > 10_000)


if __name__ == "__main__":
    unittest.main()
