#!/usr/bin/env python3
"""
labelbox_to_images.py
Download images from a Labelbox export (JSON or NDJSON) by pulling URLs from data_row.row_data
and (optionally) attachments[*].value.

Usage:
  python labelbox_to_images.py export.json --out images/
  python labelbox_to_images.py export.ndjson --out images/ --attachments
  python labelbox_to_images.py export.json --out images/ --url-key data_row.row_data
  python labelbox_to_images.py export.json --out images/ --concurrency 16

Notes:
- If links are pre-signed and expired, re-export to refresh URLs.
- Default URL field is "data_row.row_data". Use --url-key to override (dot notation, no wildcards).
"""

import argparse
import concurrent.futures as futures
import json
import mimetypes
import os
import pathlib
import re
import sys
import urllib.parse

from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

try:
    import requests
except ImportError:
    print("This script requires 'requests'. Install with: pip install requests", file=sys.stderr)
    sys.exit(1)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Download images from Labelbox JSON/NDJSON export")
    p.add_argument("export_path", help="Path to export file (.json, .ndjson, or .jsonl)")
    p.add_argument("--out", "-o", default="images", help="Output directory (default: images)")
    p.add_argument("--url-key", default="data_row.row_data",
                   help="Dotted path to the image URL in each record (default: data_row.row_data)")
    p.add_argument("--attachments", action="store_true",
                   help="Also download attachments[*].value if present")
    p.add_argument("--concurrency", type=int, default=12, help="Max concurrent downloads (default: 12)")
    p.add_argument("--timeout", type=int, default=60, help="HTTP timeout seconds (default: 60)")
    p.add_argument("--dry-run", action="store_true", help="Print what would be downloaded, but don't fetch")
    return p.parse_args()


def is_ndjson(path: str) -> bool:
    return path.lower().endswith((".ndjson", ".jsonl"))


def iter_records(path: str) -> Iterator[Dict[str, Any]]:
    if is_ndjson(path):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                yield json.loads(line)
    else:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            for rec in data:
                yield rec
        elif isinstance(data, dict):
            # Some exports place records under "items"
            items = data.get("items")
            if isinstance(items, list):
                for rec in items:
                    yield rec
            else:
                # Single record object
                yield data
        else:
            raise ValueError("Unrecognized JSON structure")


def get_by_path(obj: Dict[str, Any], path: str) -> Optional[Any]:
    """Get a value by dotted path without wildcards (e.g., 'data_row.row_data')."""
    cur: Any = obj
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


_SAFE_CHARS = "-_.() "


def sanitize_name(name: str) -> str:
    name = re.sub(r"\s+", " ", name.strip())
    return "".join(c for c in name if c.isalnum() or c in _SAFE_CHARS).strip() or "file"


def infer_ext_from_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    ext = pathlib.Path(parsed.path).suffix
    return ext if ext else ""


def infer_ext_from_ct(content_type: Optional[str]) -> str:
    if not content_type:
        return ""
    # Normalize; strip parameters
    ct = content_type.split(";")[0].strip().lower()
    # Prefer common image types
    mapping = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/tiff": ".tif",
        "image/gif": ".gif",
        "image/bmp": ".bmp",
        "image/heic": ".heic",
        "image/heif": ".heif",
    }
    if ct in mapping:
        return mapping[ct]
    # Fallback to mimetypes
    ext = mimetypes.guess_extension(ct) or ""
    return ext


def unique_path(base_dir: str, base_name: str, ext: str) -> str:
    path = os.path.join(base_dir, base_name + ext)
    if not os.path.exists(path):
        return path
    i = 2
    while True:
        p2 = os.path.join(base_dir, f"{base_name}-{i}{ext}")
        if not os.path.exists(p2):
            return p2
        i += 1


def extract_urls(rec: Dict[str, Any], url_key: str, include_attachments: bool) -> List[Tuple[str, Optional[str], str]]:
    """
    Returns list of tuples: (url, preferred_name, kind)
    kind is "row_data" or "attachment" to help with naming.
    """
    out: List[Tuple[str, Optional[str], str]] = []
    # Primary image URL
    url = get_by_path(rec, url_key)
    if isinstance(url, str):
        # Prefer external_id, then global_key, then id
        name = None
        dr = rec.get("data_row", {})
        for key in ("external_id", "global_key", "id"):
            if isinstance(dr, dict) and dr.get(key):
                name = str(dr[key])
                break
        out.append((url, name, "row_data"))
    # Attachments
    if include_attachments:
        atts = get_by_path(rec, "attachments")
        if isinstance(atts, list):
            for idx, att in enumerate(atts):
                if isinstance(att, dict):
                    val = att.get("value") or att.get("url")
                    if isinstance(val, str):
                        # Give attachments a suffix if we have a base name
                        out.append((val, None, "attachment"))
    return out


def download_one(session: requests.Session, url: str, dest_path: str, timeout: int) -> Tuple[str, Optional[str]]:
    r = session.get(url, timeout=timeout, stream=True, allow_redirects=True)
    r.raise_for_status()
    # If extension missing, try from content-type
    if os.path.splitext(dest_path)[1] == "":
        ext = infer_ext_from_ct(r.headers.get("Content-Type")) or ".jpg"
        dest_path = dest_path + ext
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    with open(dest_path, "wb") as f:
        for chunk in r.iter_content(1 << 15):
            if chunk:
                f.write(chunk)
    return dest_path, r.headers.get("Content-Type")


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)

    records = list(iter_records(args.export_path))
    if not records:
        print("No records found.", file=sys.stderr)
        sys.exit(1)

    jobs: List[Tuple[str, str]] = []
    to_fetch: List[Tuple[str, str]] = []

    for i, rec in enumerate(records):
        urls = extract_urls(rec, args.url_key, args.attachments)
        # Build base name
        dr = rec.get("data_row", {})
        base = None
        for key in ("external_id", "global_key", "id"):
            if isinstance(dr, dict) and dr.get(key):
                base = sanitize_name(str(dr[key]))
                break
        if not base:
            base = f"record-{i+1}"
        att_counter = 1
        for url, preferred_name, kind in urls:
            # Prefer specific name per url, else derive from base
            name_base = sanitize_name(preferred_name or base)
            if kind == "attachment":
                name_base = f"{name_base}__att{att_counter}"
                att_counter += 1
            # Infer extension from URL first
            ext = infer_ext_from_url(url)
            if ext and not re.match(r"^\.[A-Za-z0-9]+$", ext):
                ext = ""  # strip weird query-based "extensions"
            # Build unique path (extension may be empty; will add after HEAD/GET if needed)
            dest = unique_path(args.out, name_base, ext)
            jobs.append((url, dest))

    if args.dry_run:
        print("Planned downloads:")
        for url, dest in jobs:
            print(f"  {url} -> {dest}")
        return

    # Session + concurrent fetch
    successes = 0
    failures = 0
    with requests.Session() as session:
        def worker(job: Tuple[str, str]) -> Tuple[bool, str]:
            url, dest = job
            try:
                # If dest has no extension, we'll append based on content-type
                actual_dest = dest
                if os.path.splitext(dest)[1] == "":
                    # We'll finalize inside download_one
                    pass
                path, ct = download_one(session, url, dest, args.timeout)
                return True, path
            except Exception as e:
                return False, f"{url} :: {e}"

        with futures.ThreadPoolExecutor(max_workers=args.concurrency) as ex:
            for ok, msg in ex.map(worker, jobs):
                if ok:
                    successes += 1
                    print(f"Saved: {msg}")
                else:
                    failures += 1
                    print(f"FAILED: {msg}", file=sys.stderr)

    print(f"\nDone. Saved {successes} file(s). Failures: {failures}. Output dir: {args.out}")


if __name__ == "__main__":
    main()
