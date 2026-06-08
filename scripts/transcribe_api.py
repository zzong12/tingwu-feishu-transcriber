#!/usr/bin/env python3
"""
Transcribe a local audio file using 通义听悟 API.
Hybrid approach: Browser JS (for auth'd API calls) + Python (for OSS upload)
"""
import json, sys, time, uuid, os, subprocess, argparse
from pathlib import Path
import oss2

TMP = Path.cwd() / ".tingwu-feishu-transcriber"
TMP.mkdir(parents=True, exist_ok=True)
TMPJS = TMP / "_temp_api.js"

SESSION = "yt7"

def js_eval(js_code):
    TMPJS.write_text(js_code)
    result = subprocess.run(
        ["bash", "-c", f"opencli browser {SESSION} eval \"$(cat {TMPJS})\""],
        capture_output=True, text=True, timeout=60
    )
    return result.stdout.strip()

def get_js(var_name):
    result = subprocess.run(
        ["bash", "-c", f"opencli browser {SESSION} eval \"JSON.stringify(window['{var_name}'])\""],
        capture_output=True, text=True, timeout=30
    )
    out = result.stdout.strip()
    try:
        return json.loads(out)
    except:
        return out

def api_call(path, body, result_var):
    js = f"""
(async function() {{
    try {{
        let r = await fetch('https://tingwu.aliyun.com/api{path}', {{
            method: 'POST',
            headers: {{'Content-Type': 'application/json'}},
            body: {json.dumps(json.dumps(body))}
        }});
        let d = await r.json();
        window['{result_var}'] = d;
    }} catch(e) {{
        window['{result_var}'] = {{error: e.message}};
    }}
}})();
"""
    js_eval(js)
    time.sleep(2)
    return get_js(result_var)


def get_audio_duration(file_path):
    dur = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", file_path],
        capture_output=True, text=True, timeout=10
    )
    return float(dur.stdout.strip()) if dur.stdout.strip() else None


def transcribe(file_path, verbose=False):
    """Transcribe a local audio file. Returns transcript dict."""
    file_path = str(file_path)
    file_size = Path(file_path).stat().st_size
    file_name = Path(file_path).name
    file_stem = Path(file_path).stem
    file_ext = Path(file_path).suffix[1:]
    duration = get_audio_duration(file_path)

    if verbose:
        print(f"File: {file_path} ({file_size} bytes, {duration:.1f}s)")

    file_id = uuid.uuid4().hex[:16]

    # Step 1: generatePutLink
    if verbose:
        print("[1/5] generatePutLink...", end=" ", flush=True)

    gpl = {"action": "generatePutLink", "version": "1.0", "taskId": file_id,
           "useSts": 1, "fileSize": file_size, "dirId": 0, "fileContentType": "",
           "tag": {"showName": file_stem, "fileFormat": file_ext, "fileType": "local",
                   "lang": "cn", "roleSplitNum": 1,
                   "originalTag": json.dumps({"isVideo": False}), "client": "web"}}

    r1 = api_call("/trans/request?generatePutLink", gpl, "__gpl")
    if not r1.get("success"):
        raise Exception(f"generatePutLink failed: {json.dumps(r1, ensure_ascii=False)[:200]}")

    data = r1["data"]
    trans_id = data["transId"]
    get_link = data["getLink"]
    sts = data["sts"]

    if verbose:
        print(f"OK (transId: {trans_id})")

    # Step 2: OSS upload
    if verbose:
        print("[2/5] OSS upload...", end=" ", flush=True)

    auth = oss2.StsAuth(sts["accessKeyId"], sts["accessKeySecret"], sts["securityToken"])
    bucket = oss2.Bucket(auth, sts["endpoint"], sts.get("bucket", sts.get("bucketName", "")))

    with open(file_path, "rb") as f:
        up = bucket.put_object(sts["fileKey"], f)

    if up.status != 200:
        raise Exception(f"OSS upload failed: HTTP {up.status}")

    if verbose:
        print("OK")

    # Step 3: syncPutLink
    if verbose:
        print("[3/5] syncPutLink...", end=" ", flush=True)

    sync = {"action": "syncPutLink", "version": "1.0",
            "fileLink": get_link, "fileSize": file_size, "transId": trans_id}
    if duration:
        sync["duration"] = int(duration)

    r3 = api_call("/trans/request?syncPutLink", sync, "__sync")
    if not r3.get("success"):
        raise Exception(f"syncPutLink failed: {json.dumps(r3, ensure_ascii=False)[:200]}")

    if verbose:
        print("OK")

    # Step 4: Poll for status
    if verbose:
        print("[4/5] Transcribing...", flush=True)

    sm = {0: "success", 1: "transing", 2: "fail", 3: "upload-success",
          4: "upload-waiting", 5: "uploading"}

    status = None
    poll_count = 0
    poll_start = time.time()

    while poll_count < 120:
        poll = {"action": "getTransStatus", "version": "1.0", "userId": "",
                "transIds": [trans_id], "taskIds": [trans_id], "preview": 1}
        r4 = api_call("/trans/request?getTransStatus", poll, f"__p{poll_count}")

        items = r4.get("data", [])
        if isinstance(items, list) and len(items) > 0:
            item = items[0]
            status = item.get("status")
            progress = item.get("progress", 0)
            st = sm.get(status, f"?{status}")

            if verbose:
                elapsed = time.time() - poll_start
                print(f"  [{poll_count+1:2d}] {st} p={progress}% ({elapsed:.0f}s)", flush=True)

            if status == 0:
                break
            elif status == 2:
                msg = item.get("statusMsg", "unknown error")
                raise Exception(f"Transcription failed: {msg}")

        time.sleep(2)
        poll_count += 1

    if status != 0:
        raise Exception("Transcription timed out")

    # Step 5: Get result
    if verbose:
        print("[5/5] Getting transcript...", end=" ", flush=True)

    tr = api_call("/trans/getTransResult?", {
        "action": "getTransResult", "version": "1.0", "transId": trans_id
    }, "__tr")

    if not tr.get("success"):
        raise Exception(f"getTransResult failed: {json.dumps(tr, ensure_ascii=False)[:200]}")

    result_raw = tr["data"].get("result", "{}")
    if isinstance(result_raw, str):
        result_obj = json.loads(result_raw)
    else:
        result_obj = result_raw

    if verbose:
        print("OK")

    return {
        "trans_id": trans_id,
        "title": file_stem,
        "duration": duration,
        "result": result_obj,
        "raw": tr["data"]
    }


def extract_text(transcript):
    """Extract plain text from transcript result"""
    text_parts = []
    for pg in transcript["result"].get("pg", []):
        for sc in pg.get("sc", []):
            text_parts.append(sc.get("tc", ""))
    return "".join(text_parts)


def extract_sentences(transcript):
    """Extract sentences with speaker and timing"""
    sentences = []
    for pg in transcript["result"].get("pg", []):
        for sc in pg.get("sc", []):
            sentences.append({
                "speaker": sc.get("si", 0),
                "begin_ms": sc.get("bt", 0),
                "end_ms": sc.get("et", 0),
                "text": sc.get("tc", ""),
            })
    return sentences


def group_sentences(sentences):
    """Group consecutive sentences from same speaker"""
    if not sentences:
        return []
    groups = []
    current_speaker = sentences[0]["speaker"]
    current_text = ""
    current_start = sentences[0]["begin_ms"]
    for s in sentences:
        if s["speaker"] == current_speaker and s["begin_ms"] - current_start < 5000:
            current_text += s["text"]
        else:
            groups.append({"speaker": current_speaker, "text": current_text})
            current_speaker = s["speaker"]
            current_text = s["text"]
            current_start = s["begin_ms"]
    if current_text:
        groups.append({"speaker": current_speaker, "text": current_text})
    return groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Transcribe audio via 通义听悟 API")
    parser.add_argument("file", help="Path to audio file")
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--json", help="Save full transcript JSON to file")
    parser.add_argument("--text", help="Save plain text transcript to file")
    args = parser.parse_args()

    try:
        transcript = transcribe(args.file, verbose=args.verbose)

        if args.json:
            with open(args.json, "w") as f:
                json.dump(transcript, f, indent=2, ensure_ascii=False)
            print(f"Transcript saved: {args.json}")

        if args.text:
            plain = extract_text(transcript)
            with open(args.text, "w") as f:
                f.write(plain)
            print(f"Plain text saved: {args.text}")

        if not args.json and not args.text:
            print(json.dumps(transcript["result"], indent=2, ensure_ascii=False)[:500])
            print(f"\n=== Plain Text ===")
            print(extract_text(transcript))
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
