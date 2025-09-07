# MSEDCL Poles Annotation Project

This project contains tools and scripts for processing and managing MSEDCL (Maharashtra State Electricity Distribution Company Limited) poles annotation data from Labelbox exports.

## Overview

The project provides several Python scripts to help with:
- Extracting images from Labelbox JSON/NDJSON exports
- Filtering out previously annotated images
- Comparing multiple export files to find unique images
- Downloading and organizing annotation data

## Scripts

### 1. `extract_all_images.py`
Extracts all images from a Labelbox export file and downloads them to a specified folder.

**Usage:**
```bash
python extract_all_images.py "export.ndjson" --output-dir "~/Desktop/images"
```

### 2. `filter_new_images.py`
Filters out previously annotated images from a new JSON export, keeping only new images.

**Usage:**
```bash
python filter_new_images.py "new_export.ndjson" --previous-dirs annotated_images/ final_annotated_images/ --output "filtered_export.ndjson"
```

### 3. `compare_json_files.py`
Compares two Labelbox export files and extracts unique images from the newer file.

**Usage:**
```bash
python compare_json_files.py "newer_export.ndjson" "older_export.ndjson" --output-dir "~/Desktop/unique_images"
```

### 4. `compare_multiple_json_files.py`
Compares a new export file against multiple previous export files to find truly unique images.

**Usage:**
```bash
python compare_multiple_json_files.py "new_export.ndjson" "previous1.ndjson" "previous2.ndjson" --output-dir "~/Desktop/unique_images"
```

### 5. `labelbox_to_images.py`
Original script for converting Labelbox exports to images with annotation visualization.

### 6. `visualize_annotations.py`
Script for visualizing annotations on images.

## Features

- **Smart Filtering**: Identifies previously processed images using external_id matching
- **Batch Processing**: Handles large datasets efficiently
- **Progress Tracking**: Shows detailed progress and statistics
- **Error Handling**: Robust error handling with retry mechanisms
- **Flexible Output**: Supports various output formats and directory structures

## Requirements

- Python 3.7+
- requests
- pathlib
- json
- argparse

## Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/annotion-MSEDLC.git
cd annotion-MSEDLC
```

2. Install dependencies:
```bash
pip install requests
```

## Usage Examples

### Extract all images from an export:
```bash
python extract_all_images.py "Export project - MSEDCL Poles Annotation - 9_6_2025.ndjson" --output-dir "~/Desktop/all_images"
```

### Find unique images between two exports:
```bash
python compare_json_files.py "new_export.ndjson" "old_export.ndjson" --output-dir "~/Desktop/unique_images"
```

### Filter out previously annotated images:
```bash
python filter_new_images.py "new_export.ndjson" --previous-dirs annotated_images/ --output "new_images_only.ndjson"
```

## Project Structure

```
annotion-MSEDLC/
├── README.md
├── .gitignore
├── extract_all_images.py
├── filter_new_images.py
├── compare_json_files.py
├── compare_multiple_json_files.py
├── labelbox_to_images.py
├── visualize_annotations.py
├── FILTER_USAGE_GUIDE.md
└── ANNOTATION_SUMMARY.md
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Contact

For questions or support, please open an issue on GitHub.