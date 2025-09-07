#!/usr/bin/env python3
"""
visualize_annotations.py
Visualize Labelbox annotations on downloaded images.

Usage:
  python visualize_annotations.py export.ndjson images/ output/
  python visualize_annotations.py export.ndjson images/ output/ --sample 10
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional

try:
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np
except ImportError:
    print("This script requires 'Pillow' and 'numpy'. Install with: pip install Pillow numpy", file=sys.stderr)
    sys.exit(1)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Visualize Labelbox annotations on images")
    p.add_argument("export_path", help="Path to Labelbox export file (.json, .ndjson, or .jsonl)")
    p.add_argument("images_dir", help="Directory containing downloaded images")
    p.add_argument("output_dir", help="Output directory for annotated images")
    p.add_argument("--sample", type=int, help="Only process first N images (for testing)")
    p.add_argument("--font-size", type=int, default=12, help="Font size for labels")
    p.add_argument("--line-width", type=int, default=5, help="Line width for annotations")
    return p.parse_args()


def is_ndjson(path: str) -> bool:
    return path.lower().endswith((".ndjson", ".jsonl"))


def iter_records(path: str) -> List[Dict[str, Any]]:
    records = []
    if is_ndjson(path):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                records.append(json.loads(line))
    else:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            items = data.get("items")
            if isinstance(items, list):
                records = items
            else:
                records = [data]
    return records


def get_by_path(obj: Dict[str, Any], path: str) -> Optional[Any]:
    """Get a value by dotted path without wildcards."""
    cur: Any = obj
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def extract_annotations(record: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract all annotations from a record."""
    annotations = []
    
    # Look for annotations in projects
    projects = get_by_path(record, "projects")
    if isinstance(projects, dict):
        for project_id, project_data in projects.items():
            labels = project_data.get("labels", [])
            for label in labels:
                if isinstance(label, dict):
                    label_annotations = label.get("annotations", {})
                    objects = label_annotations.get("objects", [])
                    for obj in objects:
                        if isinstance(obj, dict):
                            annotations.append(obj)
    
    return annotations


def draw_bounding_box(draw: ImageDraw.Draw, bbox: Dict[str, Any], color: Tuple[int, int, int], 
                     line_width: int, font: ImageFont.FreeTypeFont):
    """Draw a bounding box annotation."""
    # Check for both "bbox" and "bounding_box" keys
    bbox_data = bbox.get("bbox", bbox.get("bounding_box", {}))
    if not bbox_data:
        return
    
    x = bbox_data.get("left", 0)
    y = bbox_data.get("top", 0)
    width = bbox_data.get("width", 0)
    height = bbox_data.get("height", 0)
    
    # Draw rectangle
    draw.rectangle([x, y, x + width, y + height], outline=color, width=line_width)
    
    # Draw label
    name = bbox.get("name", "Unknown")
    text_bbox = draw.textbbox((x, y - 20), name, font=font)
    draw.rectangle(text_bbox, fill=color)
    draw.text((x, y - 20), name, fill=(255, 255, 255), font=font)


def draw_polyline(draw: ImageDraw.Draw, polyline: Dict[str, Any], color: Tuple[int, int, int], 
                 line_width: int, font: ImageFont.FreeTypeFont):
    """Draw a polyline annotation."""
    points_data = polyline.get("line", [])
    if not points_data:
        return
    
    # Convert points to list of tuples
    points = []
    for point in points_data:
        x = point.get("x", 0)
        y = point.get("y", 0)
        points.append((x, y))
    
    if len(points) < 2:
        return
    
    # Draw polyline
    draw.line(points, fill=color, width=line_width)
    
    # Draw label at first point
    name = polyline.get("name", "Unknown")
    x, y = points[0]
    text_bbox = draw.textbbox((x, y - 20), name, font=font)
    draw.rectangle(text_bbox, fill=color)
    draw.text((x, y - 20), name, fill=(255, 255, 255), font=font)


def draw_polygon(draw: ImageDraw.Draw, polygon: Dict[str, Any], color: Tuple[int, int, int], 
                line_width: int, font: ImageFont.FreeTypeFont):
    """Draw a polygon annotation."""
    points_data = polygon.get("polygon", [])
    if not points_data:
        return
    
    # Convert points to list of tuples
    points = []
    for point in points_data:
        x = point.get("x", 0)
        y = point.get("y", 0)
        points.append((x, y))
    
    if len(points) < 3:
        return
    
    # Draw polygon outline
    draw.polygon(points, outline=color, width=line_width)
    
    # Draw label at centroid
    name = polygon.get("name", "Unknown")
    centroid_x = sum(p[0] for p in points) / len(points)
    centroid_y = sum(p[1] for p in points) / len(points)
    text_bbox = draw.textbbox((centroid_x, centroid_y - 20), name, font=font)
    draw.rectangle(text_bbox, fill=color)
    draw.text((centroid_x, centroid_y - 20), name, fill=(255, 255, 255), font=font)


def get_annotation_color(annotation_name: str) -> Tuple[int, int, int]:
    """Get consistent color for annotation type based on name."""
    # Define consistent colors for each annotation type - using EXACT names from the data
    # Made colors more vibrant and visible
    color_map = {
        "Low tension pole": (0, 191, 255),        # Deep sky blue (more visible)
        "high tension pole": (255, 0, 255),       # Magenta
        "distribution transformer pole": (255, 0, 0),  # Red
        "support/stay pole": (0, 255, 0),         # Bright green (more visible)
        "Feeder pole": (255, 0, 0),               # Bright red (more visible)
        "Electrical wires": (0, 0, 255),          # Blue
        "Roof pole": (0, 255, 255),               # Cyan (more visible)
        "service drops": (255, 165, 0),           # Orange (more visible)
        # Add more mappings as needed
    }
    
    return color_map.get(annotation_name, (255, 255, 0))  # Default yellow if not found
    
    # Try exact match first
    if annotation_name in color_map:
        return color_map[annotation_name]
    
    # Try partial matches for variations
    for key, color in color_map.items():
        if key.lower() in annotation_name.lower() or annotation_name.lower() in key.lower():
            return color
    
    # Default colors for unknown types
    default_colors = [
        (255, 165, 0),  # Orange
        (128, 0, 128),  # Purple
        (255, 192, 203), # Pink
        (255, 255, 0),  # Yellow
        (0, 255, 255),  # Cyan
    ]
    
    # Use hash of the name to get consistent color for unknown types
    hash_value = hash(annotation_name) % len(default_colors)
    return default_colors[hash_value]


def visualize_annotations_on_image(image_path: str, annotations: List[Dict[str, Any]], 
                                 output_path: str, font_size: int, line_width: int):
    """Visualize annotations on a single image."""
    try:
        # Open image
        with Image.open(image_path) as img:
            # Convert to RGB if necessary
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Create drawing object
            draw = ImageDraw.Draw(img)
            
            # Try to load font, fall back to default if not available
            try:
                font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", font_size)
            except:
                try:
                    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
                except:
                    font = ImageFont.load_default()
            
            # Draw each annotation
            for annotation in annotations:
                annotation_kind = annotation.get("annotation_kind", "")
                annotation_name = annotation.get("name", "Unknown")
                color = get_annotation_color(annotation_name)
                
                if annotation_kind == "ImageBoundingBox":
                    draw_bounding_box(draw, annotation, color, line_width, font)
                elif annotation_kind == "ImagePolyline":
                    draw_polyline(draw, annotation, color, line_width, font)
                elif annotation_kind == "ImagePolygon":
                    draw_polygon(draw, annotation, color, line_width, font)
                # Add more annotation types as needed
            
            # Save annotated image
            img.save(output_path, "JPEG", quality=95)
            return True
            
    except Exception as e:
        print(f"Error processing {image_path}: {e}", file=sys.stderr)
        return False


def main():
    args = parse_args()
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Load records
    print("Loading export data...")
    records = iter_records(args.export_path)
    print(f"Loaded {len(records)} records")
    
    # Create mapping from external_id to annotations
    annotation_map = {}
    for record in records:
        external_id = get_by_path(record, "data_row.external_id")
        if external_id:
            annotations = extract_annotations(record)
            if annotations:  # Only include records with annotations
                annotation_map[external_id] = annotations
    
    print(f"Found {len(annotation_map)} records with annotations")
    
    # Get list of image files
    image_files = []
    for ext in ['*.jpg', '*.jpeg', '*.png']:
        image_files.extend(Path(args.images_dir).glob(ext))
    
    print(f"Found {len(image_files)} image files")
    
    # Process images
    processed = 0
    skipped = 0
    
    for image_file in image_files:
        if args.sample and processed >= args.sample:
            break
            
        # Try to match image filename with external_id
        image_name = image_file.stem  # filename without extension
        
        # Look for matching annotation
        annotations = None
        for external_id in annotation_map.keys():
            if external_id in image_name or image_name in external_id:
                annotations = annotation_map[external_id]
                break
        
        if annotations:
            output_path = os.path.join(args.output_dir, f"annotated_{image_file.name}")
            success = visualize_annotations_on_image(
                str(image_file), annotations, output_path, 
                args.font_size, args.line_width
            )
            if success:
                print(f"✓ Processed: {image_file.name} ({len(annotations)} annotations)")
                processed += 1
            else:
                print(f"✗ Failed: {image_file.name}")
                skipped += 1
        else:
            print(f"- Skipped: {image_file.name} (no annotations)")
            skipped += 1
    
    print(f"\nDone! Processed {processed} images, skipped {skipped} images.")
    print(f"Annotated images saved to: {args.output_dir}")


if __name__ == "__main__":
    main()
