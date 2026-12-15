"""Upload the CSV files from ingestion/data/raw to the bucket in SOURCE_FILES_URL.

Creates the bucket if needed and skips files whose content is already there. Run it
after regenerating the files:

    python storage/upload.py              # upload new and changed files
    python storage/upload.py --only-new   # leave files already in the bucket alone
"""

import argparse
import hashlib
import os
import sys
from pathlib import Path

import fsspec
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCAL_FILES = REPO_ROOT / "ingestion" / "data" / "raw"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only-new", action="store_true", help="don't replace files already in the bucket")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT / ".env")
    url = os.environ.get("SOURCE_FILES_URL", "")
    if "://" not in url or url.startswith("file://"):
        print("SOURCE_FILES_URL isn't a bucket URL such as s3://coverhouse/raw. Run storage/start.sh first.")
        return 1

    fs, root = fsspec.core.url_to_fs(url.rstrip("/"))
    bucket = root.split("/", 1)[0]
    if not fs.exists(bucket):
        fs.mkdir(bucket)
        print(f"Created bucket {bucket}")
    fs.invalidate_cache(root)
    existing = {entry["name"].rsplit("/", 1)[-1]: entry for entry in fs.ls(root, detail=True)} if fs.exists(root) else {}

    uploaded = 0
    for path in sorted(LOCAL_FILES.glob("*.csv")):
        current = existing.get(path.name)
        if current and args.only_new:
            continue
        # A single-part upload's ETag is the MD5 of its content.
        if current and current.get("ETag", "").strip('"') == hashlib.md5(path.read_bytes()).hexdigest():
            continue
        fs.put_file(str(path), f"{root}/{path.name}")
        print(f"Uploaded {path.name}")
        uploaded += 1
    print(f"{uploaded} file(s) uploaded to {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
