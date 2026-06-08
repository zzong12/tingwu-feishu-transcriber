#!/usr/bin/env python3
"""
Upload audio/video to 通义听悟 (tingwu.aliyun.com) for transcription
and extract the transcript text.

Uses undetected_chromedriver (stealth Chrome automation).
"""
import json
import os
import sys
import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def upload_and_transcribe(audio_path, wait_minutes=30):
    filepath = os.path.abspath(audio_path)
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}", file=sys.stderr)
        sys.exit(1)

    file_size = os.path.getsize(filepath)
    print(f"Audio: {filepath} ({file_size/1024/1024:.1f} MB)")

    import undetected_chromedriver as uc
    opts = uc.ChromeOptions()
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")

    print("Starting Chrome...")
    driver = uc.Chrome(options=opts)
    wait = WebDriverWait(driver, 20)

    try:
        print("Opening 通义听悟...")
        driver.get("https://tingwu.aliyun.com/")
        time.sleep(5)

        # Check if we need to login
        if "login" in driver.current_url.lower() or "signin" in driver.current_url.lower():
            print("Login page detected. Please login manually in the browser window.")
            input("Press Enter after logging in...")
            time.sleep(3)

        print("Clicking '上传音视频'...")
        upload_btn = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//*[text()='上传音视频']"))
        )
        upload_btn.click()
        time.sleep(2)

        print("Clicking '上传本地音视频文件'...")
        local_upload = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//*[text()='上传本地音视频文件']"))
        )
        local_upload.click()
        time.sleep(2)

        print(f"Uploading {filepath}...")
        file_input = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[type=file]"))
        )
        file_input.send_keys(filepath)
        print("Upload initiated!")
        time.sleep(10)

        print(f"Waiting for transcription (up to {wait_minutes}min)...")
        try:
            WebDriverWait(driver, wait_minutes * 60).until(
                EC.presence_of_element_located(
                    (By.XPATH, "//*[contains(text(), '完成')]"))
            )
            print("Transcription complete!")
        except:
            print("Timeout. Extracting current content...")

        time.sleep(5)
        print("Extracting transcript...")

        transcript = ""
        for sel in [
            ".transcript-content", "[class*=transcript]",
            ".paragraph-text", "[class*=paragraph]",
        ]:
            elems = driver.find_elements(By.CSS_SELECTOR, sel)
            texts = [e.text for e in elems if e.text.strip()]
            if texts:
                transcript = "\n".join(texts)
                break

        if not transcript:
            transcript = driver.find_element(By.TAG_NAME, "body").text

        out_path = os.path.join(
            os.path.dirname(filepath),
            os.path.splitext(os.path.basename(filepath))[0] + "_transcript.md"
        )
        with open(out_path, "w") as f:
            f.write(transcript)

        print(f"Transcript saved: {out_path}")
        print(json.dumps({"transcript_path": out_path, "length": len(transcript)}))

    finally:
        driver.quit()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: upload_tingwu.py <audio_file> [wait_minutes]", file=sys.stderr)
        sys.exit(1)
    upload_and_transcribe(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30)
