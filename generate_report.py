#!/usr/bin/env python3
"""
All-in-One: JSON → Optimized HTML → Compact PDF
Handles logo optimization automatically
"""

import json
import sys
import base64
import requests
from pathlib import Path
from io import BytesIO
import subprocess
from time import sleep

# Try to import required libraries
try:
    from PIL import Image
except ImportError:
    print("[!] Installing PIL...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pillow", "--break-system-packages"])
    from PIL import Image

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("[!] Installing Playwright...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright", "--break-system-packages"])
    subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])
    from playwright.sync_api import sync_playwright

# =============================================================================
# LOGO OPTIMIZATION
# =============================================================================

def optimize_logo(url, max_width=200, quality=75):
    """Download and optimize logo"""
    try:
        print(f"    [*] Downloading: {url[:50]}...")
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        
        img = Image.open(BytesIO(response.content))
        original_size = len(response.content) / 1024
        
        # Convert to RGB
        if img.mode == 'RGBA':
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[3])
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Resize
        if img.size[0] > max_width:
            ratio = max_width / img.size[0]
            new_height = int(img.size[1] * ratio)
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
        
        # Compress
        buffer = BytesIO()
        img.save(buffer, format='JPEG', quality=quality, optimize=True)
        optimized_data = buffer.getvalue()
        optimized_size = len(optimized_data) / 1024
        
        reduction = ((original_size - optimized_size) / original_size) * 100
        print(f"    [OK] {original_size:.0f}KB -> {optimized_size:.0f}KB ({reduction:.0f}% smaller)")
        
        return f"data:image/jpeg;base64,{base64.b64encode(optimized_data).decode('utf-8')}"
    except Exception as e:
        print(f"    [!] Failed: {e}")
        return url

def optimize_json_data(json_file):
    """Load JSON and optimize logo"""
    print(f"\n[1/3] OPTIMIZING JSON DATA")
    print("-" * 60)
    
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    brand = data.get('company', {}).get('brand_name', 'Unknown')
    print(f"  Brand: {brand}")
    
    # Optimize logo if it's a URL
    if 'company' in data and 'logo_url' in data['company']:
        logo_url = data['company']['logo_url']
        if logo_url.startswith('http'):
            print(f"  Optimizing logo...")
            data['company']['logo_url'] = optimize_logo(logo_url, 150, 70)
        else:
            print(f"  Logo already optimized")
    
    return data

# =============================================================================
# HTML GENERATION
# =============================================================================

def generate_html(data, template_file, output_file):
    """Generate HTML from template and data"""
    print(f"\n[2/3] GENERATING HTML")
    print("-" * 60)
    
    # Load template
    with open(template_file, 'r', encoding='utf-8') as f:
        template = f.read()
    
    # Embed data - CRITICAL: Make sure this replacement works
    data_json = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    
    # Debug: Check if the placeholder exists
    if 'const EMBEDDED_DATA = null;' not in template:
        print("[!] WARNING: Template doesn't contain 'const EMBEDDED_DATA = null;'")
        print("[!] Searching for EMBEDDED_DATA...")
        if 'EMBEDDED_DATA' in template:
            print("[!] Found EMBEDDED_DATA but format might be different")
        else:
            print("[!] EMBEDDED_DATA not found in template at all!")
    
    html_output = template.replace(
        'const EMBEDDED_DATA = null;',
        f'const EMBEDDED_DATA = {data_json};'
    )
    
    # Verify replacement worked
    if 'const EMBEDDED_DATA = null;' in html_output:
        print("[!] ERROR: Data was NOT embedded! Replacement failed!")
        print(f"[!] Data size: {len(data_json)} bytes")
    else:
        print(f"  [OK] Data embedded successfully ({len(data_json)} bytes)")
    
    # Write HTML
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_output)
    
    size_kb = len(html_output) / 1024
    print(f"  [OK] HTML created: {output_file} ({size_kb:.0f} KB)")
    
    return output_file

# =============================================================================
# PDF CONVERSION
# =============================================================================

def convert_to_pdf(html_file, output_file):
    """Convert HTML to compact PDF"""
    print(f"\n[3/3] CONVERTING TO PDF")
    print("-" * 60)
    
    html_path = Path(html_file).absolute()
    
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        
        file_url = f"file:///{html_path}"
        page.goto(file_url)
        page.wait_for_load_state('networkidle')
        sleep(1.1)  # Ensure all rendering is done
        
        print(f"  Generating PDF (scale=0.8)...")
        page.pdf(
            path=output_file,
            format='A4',
            print_background=True,
            margin={'top': '0mm', 'right': '0mm', 'bottom': '0mm', 'left': '0mm'},
            scale=0.8
        )
        
        browser.close()
    
    size_kb = Path(output_file).stat().st_size / 1024
    print(f"  [OK] PDF created: {output_file} ({size_kb:.0f} KB)")
    
    return size_kb

# =============================================================================
# PDF MERGING
# =============================================================================

def merge_pdfs_pypdf(pdf_files, output_file):
    """Merge PDFs using PyPDF2"""
    try:
        from PyPDF2 import PdfMerger
    except ImportError:
        print("[!] Installing PyPDF2...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "PyPDF2", "--break-system-packages"])
        from PyPDF2 import PdfMerger
    
    merger = PdfMerger()
    
    for pdf in pdf_files:
        print(f"  Adding: {pdf}")
        merger.append(pdf)
    
    merger.write(output_file)
    merger.close()
    
    size_kb = Path(output_file).stat().st_size / 1024
    print(f"  [OK] Merged PDF: {output_file} ({size_kb:.0f} KB)")

# =============================================================================
# MAIN WORKFLOW (for standalone use)
# =============================================================================

def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_report.py <json_file>")
        sys.exit(1)
    
    json_file = sys.argv[1]
    
    print("\n" + "="*70)
    print("TRUSTPILOT REPORT GENERATOR - OPTIMIZED")
    print("="*70)
    
    # Determine output filenames
    json_path = Path(json_file)
    prefix = json_path.stem.replace('trustpilot_', '').replace('_data', '')
    
    html_file = f"{prefix}_report.html"
    pdf_file = f"{prefix}_report.pdf"
    
    # Run the workflow
    data = optimize_json_data(json_file)
    generate_html(data, 'report_template.html', html_file)
    convert_to_pdf(html_file, pdf_file)
    
    # Final summary
    print("\n" + "="*70)
    print("[OK] COMPLETE!")
    print("="*70)
    print(f"  PDF: {pdf_file}")
    print()

if __name__ == "__main__":
    main()