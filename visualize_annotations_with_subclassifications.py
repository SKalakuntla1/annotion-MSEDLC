#!/usr/bin/env python3
"""
visualize_annotations_with_subclassifications.py
Visualize Labelbox annotations with subclassifications on downloaded images.

Usage:
  python visualize_annotations_with_subclassifications.py export.ndjson images/ output/
  python visualize_annotations_with_subclassifications.py export.ndjson images/ output/ --sample 10
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional, Iterator

try:
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np
except ImportError:
    print("This script requires 'Pillow' and 'numpy'. Install with: pip install Pillow numpy", file=sys.stderr)
    sys.exit(1)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Visualize Labelbox annotations with subclassifications on images")
    p.add_argument("export_path", help="Path to Labelbox export file (.ndjson)")
    p.add_argument("images_dir", help="Directory containing downloaded images")
    p.add_argument("output_dir", help="Output directory for annotated images")
    p.add_argument("--sample", type=int, help="Process only N random images (for testing)")
    p.add_argument("--font-size", type=int, default=12, help="Font size for labels")
    p.add_argument("--line-width", type=int, default=5, help="Line width for annotations")
    return p.parse_args()


def get_subclassification(annotation: Dict[str, Any]) -> Optional[str]:
    """Extract subclassification from annotation."""
    classifications = annotation.get("classifications", [])
    for classification in classifications:
        if classification.get("name") == "subclassification":
            radio_answer = classification.get("radio_answer", {})
            return radio_answer.get("name")
    return None


def get_annotation_color(annotation_name: str, subclassification: Optional[str] = None) -> Tuple[int, int, int]:
    """Get consistent color for annotation type based on name and subclassification."""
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
    
    # Get base color for the annotation type
    base_color = color_map.get(annotation_name, (255, 255, 0))  # Default yellow if not found
    
    # If there's a subclassification, we could modify the color slightly
    # For now, we'll use the base color but include subclassification in the label
    return base_color


def draw_bounding_box(draw: ImageDraw.Draw, bbox: Dict[str, Any], color: Tuple[int, int, int], 
                     line_width: int, font: ImageFont.FreeTypeFont):
    """Draw a bounding box annotation with subclassification."""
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
    
    # Get subclassification
    subclassification = get_subclassification(bbox)
    
    # Draw label with subclassification
    name = bbox.get("name", "Unknown")
    if subclassification:
        label_text = f"{name} ({subclassification})"
    else:
        label_text = name
    
    text_bbox = draw.textbbox((x, y - 20), label_text, font=font)
    draw.rectangle(text_bbox, fill=color)
    draw.text((x, y - 20), label_text, fill=(255, 255, 255), font=font)


def draw_polyline(draw: ImageDraw.Draw, polyline: Dict[str, Any], color: Tuple[int, int, int], 
                 line_width: int, font: ImageFont.FreeTypeFont):
    """Draw a polyline annotation with subclassification."""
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
    
    # Get subclassification
    subclassification = get_subclassification(polyline)
    
    # Draw label with subclassification
    name = polyline.get("name", "Unknown")
    if subclassification:
        label_text = f"{name} ({subclassification})"
    else:
        label_text = name
    
    x, y = points[0]
    text_bbox = draw.textbbox((x, y - 20), label_text, font=font)
    draw.rectangle(text_bbox, fill=color)
    draw.text((x, y - 20), label_text, fill=(255, 255, 255), font=font)


def draw_polygon(draw: ImageDraw.Draw, polygon: Dict[str, Any], color: Tuple[int, int, int], 
                line_width: int, font: ImageFont.FreeTypeFont):
    """Draw a polygon annotation with subclassification."""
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
    
    # Get subclassification
    subclassification = get_subclassification(polygon)
    
    # Draw label with subclassification
    name = polygon.get("name", "Unknown")
    if subclassification:
        label_text = f"{name} ({subclassification})"
    else:
        label_text = name
    
    centroid_x = sum(p[0] for p in points) / len(points)
    centroid_y = sum(p[1] for p in points) / len(points)
    text_bbox = draw.textbbox((centroid_x, centroid_y - 20), label_text, font=font)
    draw.rectangle(text_bbox, fill=color)
    draw.text((centroid_x, centroid_y - 20), label_text, fill=(255, 255, 255), font=font)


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
                subclassification = get_subclassification(annotation)
                color = get_annotation_color(annotation_name, subclassification)
                
                if annotation_kind == "ImageBoundingBox":
                    draw_bounding_box(draw, annotation, color, line_width, font)
                elif annotation_kind == "ImagePolyline":
                    draw_polyline(draw, annotation, color, line_width, font)
                elif annotation_kind == "ImagePolygon":
                    draw_polygon(draw, annotation, color, line_width, font)
                # Add more annotation types as needed
            
            # Save annotated image
            img.save(output_path, "JPEG", quality=95)
            
    except Exception as e:
        print(f"Error processing {image_path}: {e}")


def iter_records(path: str) -> Iterator[Dict[str, Any]]:
    """Iterate through records in NDJSON file."""
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            yield json.loads(line)


def main():
    args = parse_args()
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    print("Loading export data...")
    
    # Load all records
    records = list(iter_records(args.export_path))
    print(f"Loaded {len(records)} records")
    
    # Filter records with annotations
    records_with_annotations = []
    for record in records:
        projects = record.get("projects", {})
        for project_id, project_data in projects.items():
            labels = project_data.get("labels", [])
            for label in labels:
                if isinstance(label, dict):
                    label_annotations = label.get("annotations", {})
                    objects = label_annotations.get("objects", [])
                    if objects:
                        records_with_annotations.append(record)
                        break
    
    print(f"Found {len(records_with_annotations)} records with annotations")
    
    # Get list of image files
    image_files = []
    for ext in ["*.jpg", "*.jpeg", "*.png"]:
        image_files.extend(Path(args.images_dir).glob(ext))
    
    print(f"Found {len(image_files)} image files")
    
    # Sample if requested
    if args.sample:
        import random
        records_with_annotations = random.sample(records_with_annotations, min(args.sample, len(records_with_annotations)))
        print(f"Sampling {len(records_with_annotations)} records")
    
    processed_count = 0
    skipped_count = 0
    
    for record in records_with_annotations:
        # Get image filename from external_id
        external_id = record.get("data_row", {}).get("external_id", "")
        if not external_id:
            continue
        
        # Find corresponding image file
        image_path = None
        for img_file in image_files:
            # Handle both .jpg and .jpg.jpg extensions
            # Remove the double .jpg extension from image filename for comparison
            clean_img_name = img_file.name.replace('.jpg.jpg', '.jpg')
            if external_id == clean_img_name:
                image_path = str(img_file)
                break
        
        if not image_path:
            print(f"- Skipped: {external_id} (image not found)")
            skipped_count += 1
            continue
        
        # Extract annotations
        annotations = []
        projects = record.get("projects", {})
        for project_id, project_data in projects.items():
            labels = project_data.get("labels", [])
            for label in labels:
                if isinstance(label, dict):
                    label_annotations = label.get("annotations", {})
                    objects = label_annotations.get("objects", [])
                    annotations.extend(objects)
        
        if not annotations:
            print(f"- Skipped: {external_id} (no annotations)")
            skipped_count += 1
            continue
        
        # Create output filename
        output_filename = f"annotated_{Path(image_path).name}"
        output_path = os.path.join(args.output_dir, output_filename)
        
        # Visualize annotations
        visualize_annotations_on_image(image_path, annotations, output_path, args.font_size, args.line_width)
        
        print(f"✓ Processed: {external_id} ({len(annotations)} annotations)")
        processed_count += 1
    
    print(f"\nDone! Processed {processed_count} images, skipped {skipped_count} images.")
    print(f"Annotated images saved to: {args.output_dir}/")


if __name__ == "__main__":
    main()
