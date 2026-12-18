#!/usr/bin/env python3
"""Cross-platform script to download and extract datasets into data/raw/."""

import os
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "data", "raw")

SNAP_FILES = [
    "email-Eu-core.txt.gz",
    "email-Eu-core-department-labels.txt.gz",
    "ca-HepPh.txt.gz",
    "soc-Epinions1.txt.gz",
]

ZIP_FILES = [
    ("netscience.zip", "netscience"),
    ("polblogs.zip", "polblogs"),
]


def download_file(url: str, dest_path: str, user_agent: str = "Mozilla/5.0"):
    print(f"[*] Downloading {url} -> {dest_path}...")
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest_path, "wb") as f:
        total = int(resp.headers.get("Content-Length", 0))
        downloaded = 0
        chunk_size = 64 * 1024
        while True:
            chunk = resp.read(chunk_size)
            if not chunk:
                break
            f.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                percent = (downloaded / total) * 100
                sys.stdout.write(f"\r    {downloaded // 1024} KB / {total // 1024} KB ({percent:.1f}%)")
            else:
                sys.stdout.write(f"\r    {downloaded // 1024} KB")
            sys.stdout.flush()
        print("\n    [Done]")


def main():
    os.makedirs(RAW_DIR, exist_ok=True)

    print("=== Downloading SNAP datasets ===")
    for filename in SNAP_FILES:
        dest = os.path.join(RAW_DIR, filename)
        if os.path.isfile(dest) and os.path.getsize(dest) > 0:
            print(f"[+] Already exists: {filename}")
            continue
        url = f"https://snap.stanford.edu/data/{filename}"
        download_file(url, dest)

    print("\n=== Downloading & Extracting Newman Lab datasets ===")
    for zip_name, extract_subdir in ZIP_FILES:
        dest_zip = os.path.join(RAW_DIR, zip_name)
        target_dir = os.path.join(RAW_DIR, extract_subdir)
        if not (os.path.isfile(dest_zip) and os.path.getsize(dest_zip) > 0):
            url = f"http://www-personal.umich.edu/~mejn/netdata/{zip_name}"
            download_file(url, dest_zip)
        else:
            print(f"[+] Already exists: {zip_name}")

        # Extract
        print(f"[*] Extracting {zip_name} into {target_dir}...")
        os.makedirs(target_dir, exist_ok=True)
        with zipfile.ZipFile(dest_zip, "r") as z:
            z.extractall(target_dir)
        print("    [Extracted]")

    print("\n[SUCCESS] All datasets have been downloaded into data/raw/!")


if __name__ == "__main__":
    main()
