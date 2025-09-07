# Image Filtering Script Usage Guide

## Overview
The `filter_new_images.py` script helps you filter out previously annotated images from new Labelbox exports, keeping only the new images that haven't been processed yet.

## What it does
- Reads your new JSON/NDJSON export file
- Identifies which images have already been annotated by checking existing directories or previous export files
- Creates a filtered export containing only new images
- Provides detailed statistics about the filtering process

## Usage Examples

### Basic Usage
```bash
# Filter using existing annotated image directories
python filter_new_images.py "new_export.ndjson" --previous-dirs annotated_images/ final_annotated_images/ --output "new_images_only.ndjson"
```

### Using Previous Export Files
```bash
# Filter using previous export files
python filter_new_images.py "new_export.ndjson" --previous-files "old_export1.ndjson" "old_export2.ndjson" --output "new_images_only.ndjson"
```

### Dry Run (Preview Only)
```bash
# See what would be filtered without creating output
python filter_new_images.py "new_export.ndjson" --previous-dirs annotated_images/ --dry-run --verbose
```

### Check Reference Directories
```bash
# Check what's in directories for reference
python filter_new_images.py "new_export.ndjson" --check-dirs sept3_final/ ht_poles_annotated/ --dry-run
```

## Command Line Options

- `new_export`: Path to your new Labelbox export file (required)
- `--previous-dirs`: Directories containing previously annotated images (looks for files starting with "annotated_")
- `--previous-files`: Previous export files to check against
- `--check-dirs`: Directories to check for reference (doesn't filter, just shows info)
- `--output` or `-o`: Output file path (default: adds "_filtered" to input filename)
- `--dry-run`: Preview what would be filtered without creating output
- `--verbose` or `-v`: Show detailed information about each image being processed

## How It Works

1. **Collects Previous Images**: Scans directories for files starting with "annotated_" and extracts the original external_id
2. **Reads New Export**: Parses your new export file (supports both JSON and NDJSON formats)
3. **Filters Images**: Compares external_ids and keeps only new images
4. **Creates Output**: Writes filtered export with only new images

## Example Results

From your recent run:
- **Total images in new export**: 6,537
- **Previously annotated images**: 804 (filtered out)
- **New images**: 5,733 (kept in output)
- **Percentage new**: 87.7%

## Tips

1. **Use `--dry-run` first** to see what will be filtered before creating the actual output
2. **Use `--verbose`** to see detailed information about each image being processed
3. **Check multiple directories** if you have images in different locations
4. **The script preserves all annotation data** - it only filters based on external_id

## File Formats Supported

- **Input**: JSON, NDJSON, JSONL files from Labelbox
- **Output**: NDJSON format (one JSON object per line)

## Error Handling

- The script will warn about missing directories or files
- Invalid JSON lines are skipped with warnings
- The script continues processing even if some records have issues
