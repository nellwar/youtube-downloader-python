import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import threading
import yt_dlp


def on_progress(d):
    """Callback function for progress bar during yt-dlp download."""
    if d['status'] == 'downloading':
        total_bytes = d.get('total_bytes')
        if total_bytes:
            downloaded_bytes = d.get('downloaded_bytes')
            if downloaded_bytes is not None:
                percent = int((downloaded_bytes / total_bytes) * 100)
                progress_var.set(percent)
                status_label.config(text=f"Downloading: {d['_percent_str']} at {d['_speed_str']}")
                root.update_idletasks()
    elif d['status'] == 'finished':
        status_label.config(text="Download completed.")
        progress_var.set(100)
        messagebox.showinfo("Success", f"✅ Download completed!\nSaved to: {d['info_dict']['filepath']}")


def fetch_streams():
    """Fetches all available video streams for the given URL using yt-dlp."""
    url = url_entry.get().strip()
    if not url:
        messagebox.showerror("Error", "Please enter a YouTube link")
        return

    status_label.config(text="Fetching video information...")

    # yt-dlp options for fetching formats
    ydl_opts = {
        'listformats': True,
        'quiet': True,
        'no_warnings': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        # Clear previous options
        stream_options.clear()
        quality_combo['values'] = []

        # Get all progressive streams (video + audio) and adaptive streams (video only)
        # yt-dlp handles combining them, so we just list the highest quality video streams
        formats = info.get('formats', [])

        resolutions_added = set()
        for f in formats:
            if f.get('ext') == 'mp4' and f.get('resolution') and f.get('vcodec') != 'none':
                res = f['resolution']
                if res not in resolutions_added:
                    stream_options.append(f)
                    quality_combo['values'] = (*quality_combo['values'], f"{res} ({f.get('format_note', 'Unknown')})")
                    resolutions_added.add(res)

        # Add a specific audio-only option
        audio_stream = next((f for f in formats if f.get('ext') == 'm4a' and f.get('acodec') != 'none'), None)
        if audio_stream:
            stream_options.append(audio_stream)
            quality_combo['values'] = (*quality_combo['values'], "Audio only")

        if stream_options:
            quality_combo.current(0)
            status_label.config(text=f"Streams loaded. Select a quality.")
        else:
            status_label.config(text="No streams found for this video.")
            messagebox.showwarning("Warning", "No streams found for this video!")

    except yt_dlp.utils.DownloadError as e:
        status_label.config(text="Download Error.")
        messagebox.showerror("Error", f"Failed to fetch streams: {e}")
    except Exception as e:
        status_label.config(text="An unexpected error occurred.")
        messagebox.showerror("Error", f"Failed to fetch streams: {e}")


def download_video():
    """Handles the download process in a separate thread."""
    url = url_entry.get().strip()
    if not url:
        messagebox.showerror("Error", "Please enter a YouTube link")
        return

    selected_index = quality_combo.current()
    if selected_index == -1:
        messagebox.showerror("Error", "Please select a quality")
        return

    save_path = filedialog.askdirectory()
    if not save_path:
        return

    progress_var.set(0)
    status_label.config(text="Starting download...")

    # Start the download process in a new thread to keep the GUI responsive
    threading.Thread(target=run_download, args=(url, save_path, selected_index)).start()


def run_download(url, save_path, selected_index):
    """The core download logic using yt-dlp."""
    try:
        selected_format = stream_options[selected_index]['format_id']

        ydl_opts = {
            'format': selected_format,
            'outtmpl': os.path.join(save_path, '%(title)s.%(ext)s'),
            'progress_hooks': [on_progress],
            'merge_output_format': 'mp4',
            'postprocessors': [{
                'key': 'FFmpegVideoRemuxer',
                'prefer_same_ext': True
            }],
            'quiet': True,
        }

        # Special handling for audio-only downloads
        if 'Audio only' in quality_combo['values'][selected_index]:
            ydl_opts.update({
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'outtmpl': os.path.join(save_path, '%(title)s.%(ext)s'),
            })

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

    except Exception as e:
        status_label.config(text="Download failed.")
        messagebox.showerror("Error", f"Download failed: {e}")
    finally:
        progress_var.set(0)


# GUI Setup
root = tk.Tk()
root.title("YouTube Downloader Tool (yt-dlp)")
root.resizable(width=False, height=False)
root.geometry("550x300")

url_label = tk.Label(root, text="YouTube URL:")
url_label.pack(pady=5)
url_entry = tk.Entry(root, width=60)
url_entry.pack(pady=5)

fetch_btn = tk.Button(root, text="Fetch Qualities", command=fetch_streams)
fetch_btn.pack(pady=5)

quality_label = tk.Label(root, text="Select Quality:")
quality_label.pack(pady=5)
quality_combo = ttk.Combobox(root, state="readonly", width=40)
quality_combo.pack(pady=5)

download_btn = tk.Button(root, text="Download", command=download_video)
download_btn.pack(pady=10)

# A new status label to provide user feedback
status_label = tk.Label(root, text="Waiting for URL...", font=("Helvetica", 10), fg="blue")
status_label.pack(pady=5)

progress_var = tk.IntVar()
progress_bar = ttk.Progressbar(root, variable=progress_var, maximum=100, length=450)
progress_bar.pack(pady=10)

stream_options = []

root.mainloop()


