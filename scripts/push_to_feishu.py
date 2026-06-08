#!/usr/bin/env python3
"""Push transcript to Feishu doc using lark-cli (v2 API, XML format)"""
import json, subprocess, sys, os, re, math
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPTS_DIR))

def run_lark(*args):
    result = subprocess.run(
        ["lark-cli"] + list(args),
        capture_output=True, text=True, timeout=120
    )
    if result.returncode != 0:
        print(f"  lark error: {result.stderr[:200]}", file=sys.stderr)
        return None
    try:
        return json.loads(result.stdout)
    except:
        return result.stdout.strip()


def xml_escape(s):
    if not isinstance(s, str):
        s = str(s)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def push_to_feishu(transcript, title=None, video_url=None, mindmap_text=None):
    """Create a Feishu doc with transcript content"""
    from transcribe_api import extract_text

    if not title:
        title = transcript.get("title", "Audio Transcript")

    full_text = extract_text(transcript)
    # Split by sentence-ending punctuation for readable code block lines
    import re
    full_text = re.sub(r'([。！？])', r'\1\n', full_text)

    doc_title = f"{title} - 逐字稿转写"

    lines = []

    # Title
    lines.append(f"<title>{xml_escape(doc_title)}</title>")

    # Video URL
    if video_url:
        lines.append(f"<p>视频来源：<a href=\"{xml_escape(video_url)}\">{xml_escape(video_url)}</a></p>")
        lines.append("<p></p>")

    # Meta info
    dur = transcript.get('duration', 0)
    lines.append(f"<p>时长: {dur:.0f}秒 | 字数: {len(full_text)} | 转写ID: {xml_escape(transcript.get('trans_id', ''))}</p>")
    lines.append("<p></p>")

    # Mind map
    if mindmap_text:
        lines.append("<p><b>内容脑图</b></p>")
        lines.append("<p></p>")
        lines.append(f"<whiteboard type=\"mermaid\">{mindmap_text}</whiteboard>")
        lines.append("<p></p>")

    # Full transcript in code block (single copy, easy to select/copy)
    lines.append("<p><b>全文逐字稿</b></p>")
    lines.append("<p></p>")
    lines.append(f"<pre><code>{xml_escape(full_text)}</code></pre>")

    content_xml = "\n".join(lines)

    # Split into chunks
    CHUNK_SIZE = 8000

    if len(content_xml) <= CHUNK_SIZE:
        print(f"  Creating doc: {doc_title}")
        result = run_lark("docs", "+create", "--api-version", "v2",
                          "--title", doc_title,
                          "--content", content_xml)
        if result and result.get("ok"):
            url = result["data"]["document"]["url"]
            print(f"  Doc URL: {url}")
            return url
        else:
            print(f"  Create failed: {json.dumps(result, ensure_ascii=False)[:200]}")
            return None
    else:
        first_chunk = content_xml[:CHUNK_SIZE]
        last_close = first_chunk.rfind("</p>")
        if last_close > 0:
            first_chunk = content_xml[:last_close + 4]
        else:
            first_chunk = content_xml[:CHUNK_SIZE]

        print(f"  Creating doc: {doc_title}")
        result = run_lark("docs", "+create", "--api-version", "v2",
                          "--title", doc_title,
                          "--content", first_chunk)
        if not result or not result.get("ok"):
            print(f"  Create failed: {json.dumps(result, ensure_ascii=False)[:200]}")
            return None

        url = result["data"]["document"]["url"]
        doc_token = result["data"]["document"]["document_id"]
        print(f"  Doc URL: {url}")

        remaining = content_xml[len(first_chunk):]
        for i in range(0, len(remaining), CHUNK_SIZE):
            chunk = remaining[i:i+CHUNK_SIZE]
            print(f"  Appending chunk {i//CHUNK_SIZE + 2}...", end=" ", flush=True)
            result = run_lark("docs", "+update", "--api-version", "v2",
                              "--doc", doc_token,
                              "--command", "append",
                              "--content", chunk)
            if result and result.get("ok"):
                print("OK")
            else:
                print(f"FAIL: {json.dumps(result, ensure_ascii=False)[:100]}")

        return url


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Push transcript to Feishu doc")
    parser.add_argument("--json", help="Transcript JSON file")
    parser.add_argument("--title", help="Document title")
    parser.add_argument("--url", help="Original video URL")
    parser.add_argument("--mindmap-file", help="File containing Mermaid mindmap text")
    args = parser.parse_args()

    if not args.json:
        print("Usage: push_to_feishu.py --json <transcript.json> [--title <title>] [--url <url>] [--mindmap-file <file>]")
        sys.exit(1)

    with open(args.json) as f:
        transcript = json.load(f)

    mindmap_text = None
    if args.mindmap_file:
        with open(args.mindmap_file) as f:
            mindmap_text = f.read().strip()

    url = push_to_feishu(transcript, title=args.title, video_url=args.url, mindmap_text=mindmap_text)
    if url:
        print(f"\nDoc URL: {url}")
    else:
        sys.exit(1)
