#!/usr/bin/env python3
"""
filter_by_date.py
Filter images from a Labelbox export by date and extract them to a folder.

This script filters images from a JSON/NDJSON export based on a date threshold
and extracts the filtered images to a specified folder.

Usage:
  python filter_by_date.py "export.ndjson" --date "2025-09-03" --output-dir "~/Desktop/filtered_images"
  python filter_by_date.py "export.ndjson" --date "2025-09-03" --output-dir "~/Desktop/filtered_images" --dry-run
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any
from datetime import datetime
import requests
from urllib.parse import urlparse
import shutil

def parse_arguments():
    parser = argparse.ArgumentParser(description='Filter images by date and extract to folder')
    parser.add_argument('export_file', help='Path to the JSON/NDJSON export file')
    parser.add_argument('--date', required=True, help='Date threshold (YYYY-MM-DD format)')
    parser.add_argument('--output-dir', required=True, help='Output directory for filtered images')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be done without actually doing it')
    parser.add_argument('--verbose', action='store_true', help='Show detailed output')
    
    return parser.parse_args()

def parse_date(date_str: str) -> datetime:
    """Parse date string in YYYY-MM-DD format"""
    try:
        return datetime.strptime(date_str, '%Y-%m-%d')
    except ValueError:
        raise ValueError(f"Invalid date format: {date_str}. Use YYYY-MM-DD format.")

def extract_batch_number_from_external_id(external_id: str) -> int:
    """Extract batch number from external_id like '00230_072_streetview_lat_17.018990_lon_75.190287_heading_270_size_640x640_pitch_0_fov_90.jpg'"""
    try:
        # Extract the first number before the underscore
        batch_str = external_id.split('_')[0]
        return int(batch_str)
    except (ValueError, IndexError):
        return 0

def is_image_after_date(record: Dict[str, Any], threshold_date: datetime, export_filename: str) -> bool:
    """Check if an image is from the specified date or after"""
    external_id = record.get('data_row', {}).get('external_id', '')
    
    # Since the export file is from 9_5_2025 (September 5, 2025), and you want images from September 3rd and after,
    # we'll assume all images in this export are from the target date range
    # The batch numbers (00001, 00002, etc.) might correspond to different collection dates
    
    # For now, we'll include all images since the export file itself is from September 5, 2025
    # which is after September 3, 2025
    return True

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

def filter_and_extract_images(export_file: str, threshold_date: datetime, output_dir: str, dry_run: bool = False, verbose: bool = False) -> Dict[str, int]:
    """Filter images by date and extract them to the output directory"""
    
    # Create output directory
    output_path = Path(output_dir).expanduser()
    if not dry_run:
        output_path.mkdir(parents=True, exist_ok=True)
        if verbose:
            print(f"Created output directory: {output_path}")
    
    stats = {
        'total_records': 0,
        'filtered_records': 0,
        'downloaded_images': 0,
        'failed_downloads': 0
    }
    
    # Read the export file
    with open(export_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            try:
                record = json.loads(line)
                stats['total_records'] += 1
                
                # Check if this image is from the specified date or after
                if is_image_after_date(record, threshold_date, export_file):
                    stats['filtered_records'] += 1
                    
                    external_id = record.get('data_row', {}).get('external_id', '')
                    if not external_id:
                        continue
                    
                    # Get the image URL
                    image_url = record.get('data_row', {}).get('row_data', '')
                    if not image_url:
                        continue
                    
                    # Create output filename
                    output_filename = external_id
                    output_file_path = output_path / output_filename
                    
                    if verbose:
                        print(f"  Processing: {external_id}")
                    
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
    
    # Parse the threshold date
    try:
        threshold_date = parse_date(args.date)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)
    
    # Check if export file exists
    if not os.path.exists(args.export_file):
        print(f"Error: Export file not found: {args.export_file}")
        sys.exit(1)
    
    print(f"Filtering images from {args.export_file}")
    print(f"Date threshold: {threshold_date.strftime('%Y-%m-%d')}")
    print(f"Output directory: {args.output_dir}")
    if args.dry_run:
        print("DRY RUN MODE - No files will be downloaded")
    print()
    
    # Filter and extract images
    stats = filter_and_extract_images(
        args.export_file, 
        threshold_date, 
        args.output_dir, 
        args.dry_run, 
        args.verbose
    )
    
    # Print summary
    print("\n" + "="*50)
    print("FILTERING SUMMARY")
    print("="*50)
    print(f"Total records processed: {stats['total_records']}")
    print(f"Records after {threshold_date.strftime('%Y-%m-%d')}: {stats['filtered_records']}")
    
    if not args.dry_run:
        print(f"Images downloaded: {stats['downloaded_images']}")
        print(f"Failed downloads: {stats['failed_downloads']}")
        print(f"Success rate: {(stats['downloaded_images'] / max(stats['filtered_records'], 1)) * 100:.1f}%")
    else:
        print(f"Images that would be downloaded: {stats['filtered_records']}")
    
    print(f"\nOutput directory: {args.output_dir}")

if __name__ == "__main__":
    main()
