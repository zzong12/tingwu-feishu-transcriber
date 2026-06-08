#!/usr/bin/env python3
"""
YouTube/Bilibili → 通义听悟 transcription → Feishu doc
Full end-to-end workflow.
"""
import json, sys, os, subprocess, argparse, time
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPTS_DIR))
from check_env import check_environment
from transcribe_api import transcribe, extract_text
from push_to_feishu import push_to_feishu

TMP = Path.cwd() / ".tingwu-feishu-transcriber"
TMP.mkdir(parents=True, exist_ok=True)


def download_audio(url):
    """Download audio from URL using yt-dlp"""
    print(f"[1/3] Downloading audio: {url}")

    # Use yt-dlp directly
    output = str(TMP / "%(title)s.%(ext)s")
    result = subprocess.run(
        ["yt-dlp", "-x", "--audio-format", "mp3", "--audio-quality", "0",
         "-o", output, url],
        capture_output=True, text=True, timeout=600
    )

    if result.returncode != 0:
        print(f"  Download failed: {result.stderr[:300]}")
        sys.exit(1)

    # Find the output file
    files = list(TMP.glob("*.mp3"))
    if not files:
        # Check for other extensions
        files = list(TMP.glob("*"))
        files = [f for f in files if f.is_file() and f.suffix != ".py"]

    if not files:
        print("  Could not find downloaded file")
        sys.exit(1)

    # Get the most recent file
    audio_file = max(files, key=lambda f: f.stat().st_mtime)
    print(f"  Downloaded: {audio_file.name} ({audio_file.stat().st_size / 1024 / 1024:.1f} MB)")

    return audio_file


def main():
    parser = argparse.ArgumentParser(description="Youtube/B站 → 听悟 → Feishu 工作流")
    parser.add_argument("url", help="视频URL")
    parser.add_argument("--doc-url", help="已有的飞书文档URL（追加内容）")
    parser.add_argument("--skip-env-check", action="store_true", help="跳过环境检查")
    args = parser.parse_args()

    if not args.skip_env_check:
        if not check_environment(require_session=True):
            sys.exit(1)

    # Step 1: Download
    audio_file = download_audio(args.url)

    # Step 2: Transcribe
    print(f"\n[2/3] Transcribing via 通义听悟 API...")
    result = transcribe(str(audio_file), verbose=True)
    print(f"  Transcribed: {len(extract_text(result))} characters")

    # Check for optional mindmap file
    mindmap_text = None
    mindmap_path = TMP / f"{audio_file.stem}_mindmap.txt"
    if mindmap_path.exists():
        mindmap_text = mindmap_path.read_text().strip()
        print(f"  Found mindmap: {mindmap_path}")

    # Step 3: Push to Feishu
    print(f"\n[3/3] Pushing to Feishu doc...")
    title = audio_file.stem.replace("_", " ").replace("-", " ")[:100]
    url = push_to_feishu(result, title=title, video_url=args.url, mindmap_text=mindmap_text)

    print(f"\n=== Done ===")
    print(f"Feishu Doc: {url}")

    # Save transcript JSON for reference
    json_path = TMP / f"{audio_file.stem}_transcript.json"
    with open(json_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"Transcript saved: {json_path}")


if __name__ == "__main__":
    main()
