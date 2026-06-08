#!/usr/bin/env python3
import argparse
import sys
import subprocess
import json
import os


def check_yt_dlp():
    try:
        subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("yt-dlp not found. Installing...")
        subprocess.run([sys.executable, "-m", "pip", "install", "yt-dlp"], check=True)


USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def get_video_info(url):
    result = subprocess.run(
        ["yt-dlp", "--dump-json", "--no-playlist",
         "--user-agent", USER_AGENT, url],
        capture_output=True, text=True, check=True
    )
    return json.loads(result.stdout)


def download_audio(url, output_dir):
    check_yt_dlp()
    info = get_video_info(url)
    title = info.get("title", "Unknown")
    duration = info.get("duration", 0)
    extractor = info.get("extractor", "unknown")

    print(f"Title: {title}")
    print(f"Duration: {int(duration) // 60}:{int(duration) % 60:02d}")
    print(f"Source: {extractor}")
    print(f"Output: {output_dir}")

    cmd = [
        "yt-dlp",
        "-x", "--audio-format", "mp3", "--audio-quality", "0",
        "-o", os.path.join(output_dir, "%(title)s.%(ext)s"),
        "--no-playlist",
        "--user-agent", USER_AGENT,
        url,
    ]

    subprocess.run(cmd, check=True)

    ext = "mp3"
    filename = f"{title}.{ext}"
    filepath = os.path.join(output_dir, filename)

    if not os.path.exists(filepath):
        safe_title = title.translate(str.maketrans('', '', '\\/:*?"<>|'))
        filepath = os.path.join(output_dir, f"{safe_title}.{ext}")
        if not os.path.exists(filepath):
            for f in os.listdir(output_dir):
                if f.endswith(".mp3") and f.startswith(title[:20]):
                    filepath = os.path.join(output_dir, f)
                    break

    print(f"\nDownloaded: {filepath}")
    return filepath, title


def main():
    parser = argparse.ArgumentParser(description="Download audio from YouTube/Bilibili")
    parser.add_argument("url", help="Video URL")
    parser.add_argument("-o", "--output", default=os.path.expanduser("~/Downloads"),
                        help="Output directory")
    args = parser.parse_args()

    try:
        filepath, title = download_audio(args.url, args.output)
        print(json.dumps({"filepath": filepath, "title": title}))
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
