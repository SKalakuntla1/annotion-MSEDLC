#!/usr/bin/env python3
"""
filter_new_images.py
Filter out previously annotated images from a new Labelbox export, keeping only new images.

This script helps when you have a new JSON/NDJSON export that contains both previously 
annotated images and new images. It will identify which images have already been 
processed and create a filtered export with only the new images.

Usage:
  python filter_new_images.py new_export.ndjson --previous-dirs annotated_images/ final_annotated_images/ --output filtered_export.ndjson
  python filter_new_images.py new_export.ndjson --previous-files old_export1.ndjson old_export2.ndjson --output filtered_export.ndjson
  python filter_new_images.py new_export.ndjson --check-dirs annotated_images/ --dry-run
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Set
import glob


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Filter out previously annotated images from new export")
    p.add_argument("new_export", help="Path to new Labelbox export file (.json, .ndjson, or .jsonl)")
    p.add_argument("--previous-dirs", nargs="+", help="Directories containing previously annotated images")
    p.add_argument("--previous-files", nargs="+", help="Previous export files to check against")
    p.add_argument("--check-dirs", nargs="+", help="Directories to check for existing annotated images (for reference)")
    p.add_argument("--output", "-o", help="Output file for filtered export (default: filtered_export.ndjson)")
    p.add_argument("--dry-run", action="store_true", help="Show what would be filtered without creating output")
    p.add_argument("--verbose", "-v", action="store_true", help="Show detailed information about filtering")
    return p.parse_args()


def is_ndjson(path: str) -> bool:
    """Check if file is NDJSON format."""
    return path.lower().endswith((".ndjson", ".jsonl"))


def get_external_ids_from_export(export_path: str) -> Set[str]:
    """Extract external_ids from a Labelbox export file."""
    external_ids = set()
    
    if is_ndjson(export_path):
        with open(export_path, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                    external_id = record.get("data_row", {}).get("external_id")
                    if external_id:
                        external_ids.add(external_id)
                except json.JSONDecodeError as e:
                    print(f"Warning: Invalid JSON on line {line_num} in {export_path}: {e}", file=sys.stderr)
    else:
        with open(export_path, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
                if isinstance(data, list):
                    records = data
                elif isinstance(data, dict):
                    records = data.get("items", [data])
                else:
                    records = []
                
                for record in records:
                    external_id = record.get("data_row", {}).get("external_id")
                    if external_id:
                        external_ids.add(external_id)
            except json.JSONDecodeError as e:
                print(f"Error: Invalid JSON in {export_path}: {e}", file=sys.stderr)
                return set()
    
    return external_ids


def get_external_ids_from_directory(directory: str) -> Set[str]:
    """Extract external_ids from annotated image filenames in a directory."""
    external_ids = set()
    
    if not os.path.exists(directory):
        print(f"Warning: Directory {directory} does not exist", file=sys.stderr)
        return external_ids
    
    # Look for annotated image files (typically start with "annotated_")
    pattern = os.path.join(directory, "annotated_*.jpg")
    annotated_files = glob.glob(pattern)
    
    for file_path in annotated_files:
        filename = os.path.basename(file_path)
        # Remove "annotated_" prefix and ".jpg" suffix to get original external_id
        if filename.startswith("annotated_") and filename.endswith(".jpg"):
            external_id = filename[10:-4]  # Remove "annotated_" (10 chars) and ".jpg" (4 chars)
            external_ids.add(external_id)
    
    return external_ids


def get_all_previous_external_ids(args: argparse.Namespace) -> Set[str]:
    """Get all external_ids from previous exports and directories."""
    all_previous_ids = set()
    
    # Check previous export files
    if args.previous_files:
        for file_path in args.previous_files:
            if os.path.exists(file_path):
                print(f"Reading previous export: {file_path}")
                file_ids = get_external_ids_from_export(file_path)
                all_previous_ids.update(file_ids)
                print(f"  Found {len(file_ids)} external_ids")
            else:
                print(f"Warning: Previous export file {file_path} does not exist", file=sys.stderr)
    
    # Check previous directories
    if args.previous_dirs:
        for directory in args.previous_dirs:
            if os.path.exists(directory):
                print(f"Reading previous directory: {directory}")
                dir_ids = get_external_ids_from_directory(directory)
                all_previous_ids.update(dir_ids)
                print(f"  Found {len(dir_ids)} external_ids")
            else:
                print(f"Warning: Previous directory {directory} does not exist", file=sys.stderr)
    
    # Check reference directories (for information only)
    if args.check_dirs:
        for directory in args.check_dirs:
            if os.path.exists(directory):
                print(f"Checking reference directory: {directory}")
                dir_ids = get_external_ids_from_directory(directory)
                print(f"  Found {len(dir_ids)} external_ids (for reference)")
    
    return all_previous_ids


def filter_export(new_export_path: str, previous_external_ids: Set[str], output_path: str, verbose: bool = False, dry_run: bool = False) -> Dict[str, int]:
    """Filter the new export to only include new images."""
    new_records = []
    filtered_count = 0
    total_count = 0
    
    if is_ndjson(new_export_path):
        with open(new_export_path, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                
                try:
                    record = json.loads(line)
                    total_count += 1
                    
                    external_id = record.get("data_row", {}).get("external_id")
                    if external_id and external_id not in previous_external_ids:
                        new_records.append(record)
                        if verbose:
                            print(f"  Keeping new image: {external_id}")
                    else:
                        filtered_count += 1
                        if verbose and external_id:
                            print(f"  Filtering out existing image: {external_id}")
                        
                except json.JSONDecodeError as e:
                    print(f"Warning: Invalid JSON on line {line_num}: {e}", file=sys.stderr)
    else:
        with open(new_export_path, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
                if isinstance(data, list):
                    records = data
                elif isinstance(data, dict):
                    records = data.get("items", [data])
                else:
                    records = []
                
                for record in records:
                    total_count += 1
                    external_id = record.get("data_row", {}).get("external_id")
                    if external_id and external_id not in previous_external_ids:
                        new_records.append(record)
                        if verbose:
                            print(f"  Keeping new image: {external_id}")
                    else:
                        filtered_count += 1
                        if verbose and external_id:
                            print(f"  Filtering out existing image: {external_id}")
                            
            except json.JSONDecodeError as e:
                print(f"Error: Invalid JSON in {new_export_path}: {e}", file=sys.stderr)
                return {"total": 0, "new": 0, "filtered": 0}
    
    # Write filtered output
    if not dry_run and new_records:
        with open(output_path, "w", encoding="utf-8") as f:
            for record in new_records:
                f.write(json.dumps(record) + "\n")
    
    return {
        "total": total_count,
        "new": len(new_records),
        "filtered": filtered_count
    }


def main():
    args = parse_args()
    
    if not os.path.exists(args.new_export):
        print(f"Error: New export file {args.new_export} does not exist", file=sys.stderr)
        sys.exit(1)
    
    # Set default output path
    if not args.output:
        base_name = os.path.splitext(args.new_export)[0]
        args.output = f"{base_name}_filtered.ndjson"
    
    print(f"Processing new export: {args.new_export}")
    print(f"Output file: {args.output}")
    
    # Get all previous external_ids
    print("\nCollecting previous external_ids...")
    previous_external_ids = get_all_previous_external_ids(args)
    print(f"Total previous external_ids found: {len(previous_external_ids)}")
    
    if not previous_external_ids:
        print("Warning: No previous external_ids found. All images will be considered new.")
    
    # Filter the new export
    print(f"\nFiltering new export...")
    if args.verbose:
        print("Detailed filtering:")
    
    stats = filter_export(args.new_export, previous_external_ids, args.output, args.verbose, args.dry_run)
    
    # Print summary
    print(f"\nFiltering Summary:")
    print(f"  Total images in new export: {stats['total']}")
    print(f"  Previously annotated images: {stats['filtered']}")
    print(f"  New images: {stats['new']}")
    
    if stats['total'] > 0:
        percentage = (stats['new'] / stats['total']) * 100
        print(f"  Percentage new: {percentage:.1f}%")
    
    if args.dry_run:
        print("\nDry run completed. No output file created.")
    elif stats['new'] > 0:
        print(f"\nFiltered export saved to: {args.output}")
    else:
        print("\nNo new images found. No output file created.")


if __name__ == "__main__":
    main()
