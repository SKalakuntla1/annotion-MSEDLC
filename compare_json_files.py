#!/usr/bin/env python3
"""
compare_json_files.py
Compare two Labelbox export files and extract unique images from the newer file.

This script compares two JSON/NDJSON export files and finds images that exist in the 
newer file but not in the older file, then downloads those unique images.

Usage:
  python compare_json_files.py "newer_export.ndjson" "older_export.ndjson" --output-dir "~/Desktop/unique_images"
  python compare_json_files.py "newer_export.ndjson" "older_export.ndjson" --output-dir "~/Desktop/unique_images" --dry-run
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Set
import requests
import shutil

def parse_arguments():
    parser = argparse.ArgumentParser(description='Compare two JSON files and extract unique images')
    parser.add_argument('newer_file', help='Path to the newer JSON/NDJSON export file')
    parser.add_argument('older_file', help='Path to the older JSON/NDJSON export file')
    parser.add_argument('--output-dir', required=True, help='Output directory for unique images')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be done without actually doing it')
    parser.add_argument('--verbose', action='store_true', help='Show detailed output')
    
    return parser.parse_args()

def load_external_ids(export_file: str, verbose: bool = False) -> Set[str]:
    """Load all external_ids from a JSON/NDJSON export file"""
    external_ids = set()
    
    if verbose:
        print(f"Loading external IDs from: {export_file}")
    
    with open(export_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            try:
                record = json.loads(line)
                external_id = record.get('data_row', {}).get('external_id', '')
                if external_id:
                    external_ids.add(external_id)
                
                # Progress indicator
                if line_num % 1000 == 0 and verbose:
                    print(f"  Processed {line_num} records...")
                    
            except json.JSONDecodeError as e:
                if verbose:
                    print(f"  Error parsing line {line_num}: {e}")
                continue
    
    if verbose:
        print(f"  Loaded {len(external_ids)} unique external IDs")
    
    return external_ids

def download_image(url: str, output_path: str, verbose: bool = False) -> bool:
    """Download an image from URL to the specified path"""
    try:
        if verbose:
            print(f"  Downloading: {url}")
        
        response = requests.get(url, stream=True)
        response.raise_for_status()
        
        with open(output_path, 'wb') as f:
            shutil.copyfileobj(response.raw, f)
        
        return True
    except Exception as e:
        if verbose:
            print(f"  Error downloading {url}: {e}")
        return False

def extract_unique_images(newer_file: str, older_external_ids: Set[str], output_dir: str, dry_run: bool = False, verbose: bool = False) -> Dict[str, int]:
    """Extract images from newer file that are not in older file"""
    
    # Create output directory
    output_path = Path(output_dir).expanduser()
    if not dry_run:
        output_path.mkdir(parents=True, exist_ok=True)
        if verbose:
            print(f"Created output directory: {output_path}")
    
    stats = {
        'total_records': 0,
        'unique_records': 0,
        'downloaded_images': 0,
        'failed_downloads': 0
    }
    
    if verbose:
        print(f"Processing newer file: {newer_file}")
        print(f"Looking for images not in older file...")
    
    # Read the newer export file
    with open(newer_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            try:
                record = json.loads(line)
                stats['total_records'] += 1
                
                external_id = record.get('data_row', {}).get('external_id', '')
                if not external_id:
                    continue
                
                # Check if this image is NOT in the older file
                if external_id not in older_external_ids:
                    stats['unique_records'] += 1
                    
                    # Get the image URL
                    image_url = record.get('data_row', {}).get('row_data', '')
                    if not image_url:
                        continue
                    
                    # Create output filename
                    output_filename = external_id
                    output_file_path = output_path / output_filename
                    
                    if verbose:
                        print(f"  Found unique image: {external_id}")
                    
                    if not dry_run:
                        # Download the image
                        if download_image(image_url, output_file_path, verbose):
                            stats['downloaded_images'] += 1
                        else:
                            stats['failed_downloads'] += 1
                    else:
                        if verbose:
                            print(f"    Would download to: {output_file_path}")
                
                # Progress indicator
                if line_num % 1000 == 0:
                    print(f"Processed {line_num} records...")
                    
            except json.JSONDecodeError as e:
                if verbose:
                    print(f"Error parsing line {line_num}: {e}")
                continue
    
    return stats

def main():
    args = parse_arguments()
    
    # Check if both files exist
    if not os.path.exists(args.newer_file):
        print(f"Error: Newer file not found: {args.newer_file}")
        sys.exit(1)
    
    if not os.path.exists(args.older_file):
        print(f"Error: Older file not found: {args.older_file}")
        sys.exit(1)
    
    print(f"Comparing JSON files:")
    print(f"  Newer file: {args.newer_file}")
    print(f"  Older file: {args.older_file}")
    print(f"  Output directory: {args.output_dir}")
    if args.dry_run:
        print("  DRY RUN MODE - No files will be downloaded")
    print()
    
    # Load external IDs from older file
    print("Step 1: Loading external IDs from older file...")
    older_external_ids = load_external_ids(args.older_file, args.verbose)
    print(f"Found {len(older_external_ids)} images in older file")
    print()
    
    # Extract unique images from newer file
    print("Step 2: Finding unique images in newer file...")
    stats = extract_unique_images(
        args.newer_file, 
        older_external_ids, 
        args.output_dir, 
        args.dry_run, 
        args.verbose
    )
    
    # Print summary
    print("\n" + "="*60)
    print("COMPARISON SUMMARY")
    print("="*60)
    print(f"Images in older file: {len(older_external_ids)}")
    print(f"Total records in newer file: {stats['total_records']}")
    print(f"Unique images in newer file: {stats['unique_records']}")
    print(f"Percentage unique: {(stats['unique_records'] / max(stats['total_records'], 1)) * 100:.1f}%")
    
    if not args.dry_run:
        print(f"Images downloaded: {stats['downloaded_images']}")
        print(f"Failed downloads: {stats['failed_downloads']}")
        print(f"Success rate: {(stats['downloaded_images'] / max(stats['unique_records'], 1)) * 100:.1f}%")
    else:
        print(f"Images that would be downloaded: {stats['unique_records']}")
    
    print(f"\nOutput directory: {args.output_dir}")

if __name__ == "__main__":
    main()
