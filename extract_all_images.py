#!/usr/bin/env python3
"""
extract_all_images.py
Extract all images from a Labelbox export file and download them to a folder.

This script reads a JSON/NDJSON export file and downloads all images to a specified folder.

Usage:
  python extract_all_images.py "export.ndjson" --output-dir "~/Desktop/all_images"
  python extract_all_images.py "export.ndjson" --output-dir "~/Desktop/all_images" --dry-run
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any
import requests
import shutil

def parse_arguments():
    parser = argparse.ArgumentParser(description='Extract all images from a JSON export file')
    parser.add_argument('export_file', help='Path to the JSON/NDJSON export file')
    parser.add_argument('--output-dir', required=True, help='Output directory for all images')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be done without actually doing it')
    parser.add_argument('--verbose', action='store_true', help='Show detailed output')
    
    return parser.parse_args()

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

def extract_all_images(export_file: str, output_dir: str, dry_run: bool = False, verbose: bool = False) -> Dict[str, int]:
    """Extract all images from the export file"""
    
    # Create output directory
    output_path = Path(output_dir).expanduser()
    if not dry_run:
        output_path.mkdir(parents=True, exist_ok=True)
        if verbose:
            print(f"Created output directory: {output_path}")
    
    stats = {
        'total_records': 0,
        'images_found': 0,
        'downloaded_images': 0,
        'failed_downloads': 0,
        'skipped_images': 0
    }
    
    if verbose:
        print(f"Processing export file: {export_file}")
        print(f"Extracting all images...")
    
    # Read the export file
    with open(export_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            try:
                record = json.loads(line)
                stats['total_records'] += 1
                
                external_id = record.get('data_row', {}).get('external_id', '')
                if not external_id:
                    stats['skipped_images'] += 1
                    continue
                
                # Get the image URL
                image_url = record.get('data_row', {}).get('row_data', '')
                if not image_url:
                    stats['skipped_images'] += 1
                    continue
                
                stats['images_found'] += 1
                
                # Create output filename
                output_filename = external_id
                output_file_path = output_path / output_filename
                
                # Check if file already exists
                if output_file_path.exists():
                    if verbose:
                        print(f"  Skipping existing file: {external_id}")
                    continue
                
                if verbose:
                    print(f"  Found image: {external_id}")
                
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
    
    # Check if file exists
    if not os.path.exists(args.export_file):
        print(f"Error: Export file not found: {args.export_file}")
        sys.exit(1)
    
    print(f"Extracting images from JSON file:")
    print(f"  Export file: {args.export_file}")
    print(f"  Output directory: {args.output_dir}")
    if args.dry_run:
        print("  DRY RUN MODE - No files will be downloaded")
    print()
    
    # Extract all images
    stats = extract_all_images(
        args.export_file, 
        args.output_dir, 
        args.dry_run, 
        args.verbose
    )
    
    # Print summary
    print("\n" + "="*60)
    print("EXTRACTION SUMMARY")
    print("="*60)
    print(f"Total records processed: {stats['total_records']}")
    print(f"Images found: {stats['images_found']}")
    print(f"Skipped (no URL/external_id): {stats['skipped_images']}")
    
    if not args.dry_run:
        print(f"Images downloaded: {stats['downloaded_images']}")
        print(f"Failed downloads: {stats['failed_downloads']}")
        print(f"Success rate: {(stats['downloaded_images'] / max(stats['images_found'], 1)) * 100:.1f}%")
    else:
        print(f"Images that would be downloaded: {stats['images_found']}")
    
    print(f"\nOutput directory: {args.output_dir}")

if __name__ == "__main__":
    main()
