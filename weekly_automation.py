#!/usr/bin/env python3
"""
Weekly Trustpilot Report Generation
Runs on Monday mornings to generate and merge weekly reports
"""

import os
import sys
import json
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime, timedelta
import subprocess

# Load environment variables
load_dotenv()

BRANDS = os.getenv('BRANDS', '').split(',')
MAX_PAGES = int(os.getenv('MAX_PAGES', 10))
GDRIVE_FOLDER_ID = os.getenv('GOOGLE_DRIVE_FOLDER_ID', '').split('?')[0].strip()
KEEP_INDIVIDUAL_PDFS = os.getenv('KEEP_INDIVIDUAL_PDFS', 'false').lower() == 'true'

# Import from existing scripts
sys.path.insert(0, str(Path(__file__).parent))
from generate_report import optimize_logo, generate_html, convert_to_pdf, merge_pdfs_pypdf

def get_week_key(date_str=None):
    """Get ISO week key (e.g., '2025-W01')"""
    if date_str:
        dt = datetime.fromisoformat(date_str.split('T')[0])
    else:
        dt = datetime.now()
    return f"{dt.year}-W{dt.isocalendar()[1]:02d}"

def get_previous_week():
    """Get previous week's key"""
    today = datetime.now()
    last_week = today - timedelta(days=7)
    return f"{last_week.year}-W{last_week.isocalendar()[1]:02d}"

def mark_week_complete(brand):
    """Mark the previous week as complete"""
    safe_name = brand.replace(".", "_")
    filename = f"{safe_name}_weekly_data.json"
    
    if not os.path.exists(filename):
        return
    
    with open(filename, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    prev_week = get_previous_week()
    
    if prev_week in data.get('weeks', {}):
        data['weeks'][prev_week]['complete'] = True
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        print(f"  Week {prev_week}: Marked as complete")

def transform_to_old_format(weekly_data, week_key, prev_week_key):
    """
    Transform week-based JSON to old single-week format for HTML template
    
    Input (weekly_data):
    {
      "company": {...},
      "weeks": {
        "2025-W52": {
          "reviews": [...],
          "start": "...",
          "end": "..."
        }
      }
    }
    
    Output (old format):
    {
      "company": {...},
      "reviews": [...],  <- Current week's reviews
      "extraction_date": "...",
      "total_reviews_extracted": N
    }
    """
    if week_key not in weekly_data.get('weeks', {}):
        return None
    
    current_week = weekly_data['weeks'][week_key]
    
    # Transform to old format
    old_format = {
        "company": weekly_data['company'].copy(),
        "reviews": current_week['reviews'],
        "extraction_date": current_week['scraped_at'],
        "total_reviews_extracted": len(current_week['reviews'])
    }
    
    # Calculate past_week_reviews (for current week)
    old_format['company']['past_week_reviews'] = len(current_week['reviews'])
    
    return old_format

def generate_weekly_report(brand):
    """Generate PDF report for a single brand's weekly data"""
    safe_name = brand.replace(".", "_")
    data_file = f"{safe_name}_weekly_data.json"
    
    print(f"\n{'='*60}")
    print(f"Generating report: {brand}")
    print('='*60)
    
    # Load weekly data
    if not os.path.exists(data_file):
        print(f"[!] No data file: {data_file}")
        return None
    
    with open(data_file, 'r', encoding='utf-8') as f:
        weekly_data = json.load(f)
    
    # Get current and previous week keys
    prev_week = get_previous_week()
    
    # Find the most recent complete week for comparison
    complete_weeks = [k for k, v in weekly_data.get('weeks', {}).items() 
                     if v.get('complete', False)]
    complete_weeks.sort(reverse=True)
    
    if not complete_weeks:
        print(f"[!] No complete weeks found")
        return None
    
    current_week = complete_weeks[0]  # Most recent complete week
    comparison_week = complete_weeks[1] if len(complete_weeks) > 1 else None
    
    print(f"  Report period: {current_week} ({weekly_data['weeks'][current_week]['start'][:10]} to {weekly_data['weeks'][current_week]['end'][:10]})")
    if comparison_week:
        print(f"  Comparison period: {comparison_week}")
    
    # Get review counts
    current_count = len(weekly_data['weeks'][current_week]['reviews'])
    prev_count = len(weekly_data['weeks'][comparison_week]['reviews']) if comparison_week else 0
    
    print(f"  Current week reviews: {current_count}")
    print(f"  Previous week reviews: {prev_count}")
    
    if current_count == 0:
        print(f"[!] No data for {current_week}")
        return None
    
    # Transform to old format
    old_format_data = transform_to_old_format(weekly_data, current_week, comparison_week)
    if not old_format_data:
        print(f"[!] Failed to transform data")
        return None
    
    # Optimize data (logo)
    print("\n[*] Optimizing data...")
    print(f"  Brand: {old_format_data['company']['brand_name']}")
    
    if 'logo_url' in old_format_data['company'] and old_format_data['company']['logo_url'].startswith('http'):
        print("  Optimizing logo...")
        old_format_data['company']['logo_url'] = optimize_logo(
            old_format_data['company']['logo_url'],
            max_width=150,
            quality=70
        )
    
    # Generate HTML
    html_file = f"{safe_name}_report_{current_week}.html"
    pdf_file = f"{safe_name}_report_{current_week}.pdf"
    
    print("\n[*] Generating HTML...")
    generate_html(old_format_data, 'report_template.html', html_file)
    
    # Convert to PDF
    print("\n[*] Converting to PDF...")
    convert_to_pdf(html_file, pdf_file)
    
    # Clean up HTML
    os.remove(html_file)
    
    return pdf_file

def main():
    print("\n" + "="*70)
    print("WEEKLY TRUSTPILOT REPORT GENERATION")
    print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("="*70)
    
    if not BRANDS or BRANDS == ['']:
        print("[!] No brands found in .env file")
        return
    
    print(f"\nBrands: {len(BRANDS)}")
    
    # Step 1: Mark previous week as complete
    print("\n" + "="*70)
    print("[STEP 1] MARKING PREVIOUS WEEK AS COMPLETE")
    print("="*70)
    
    for brand in BRANDS:
        brand = brand.strip()
        if brand:
            mark_week_complete(brand)
    
    # Step 2: Generate individual reports
    print("\n" + "="*70)
    print("[STEP 2] GENERATING REPORTS")
    print("="*70)
    
    pdfs = []
    for brand in BRANDS:
        brand = brand.strip()
        if not brand:
            continue
        
        try:
            pdf = generate_weekly_report(brand)
            if pdf:
                pdfs.append(pdf)
        except Exception as e:
            print(f"[!] Failed for {brand}: {e}")
            import traceback
            traceback.print_exc()
    
    if not pdfs:
        print("[!] No PDFs generated")
        return
    
    # Step 3: Merge PDFs
    print("\n" + "="*70)
    print("[STEP 3] MERGING REPORTS")
    print("="*70)
    
    week_key = get_previous_week()
    merged_pdf = f"trustpilot_weekly_report_{week_key}.pdf"
    
    if len(pdfs) == 1:
        os.rename(pdfs[0], merged_pdf)
        print(f"\n[OK] Single report: {merged_pdf}")
    else:
        print(f"\n[*] Merging {len(pdfs)} PDFs...")
        merge_pdfs_pypdf(pdfs, merged_pdf)
    
    # Step 4: Clean up individual PDFs (if configured)
    if not KEEP_INDIVIDUAL_PDFS and len(pdfs) > 1:
        print("\n[*] Cleaning up individual PDFs...")
        for pdf in pdfs:
            os.remove(pdf)
            print(f"  [OK] Deleted: {pdf}")
    
    # Step 5: Upload to Google Drive (if configured)
    if GDRIVE_FOLDER_ID:
        print("\n" + "="*70)
        print("[STEP 4] UPLOADING TO GOOGLE DRIVE")
        print("="*70)
        
        try:
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from google.auth.transport.requests import Request
            from googleapiclient.discovery import build
            from googleapiclient.http import MediaFileUpload
            import pickle
            
            SCOPES = ['https://www.googleapis.com/auth/drive.file']
            
            creds = None
            if os.path.exists('token.pickle'):
                with open('token.pickle', 'rb') as token:
                    creds = pickle.load(token)
            
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    if not os.path.exists('credentials.json'):
                        print("[!] No credentials.json found. Skipping upload.")
                    else:
                        flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
                        creds = flow.run_local_server(port=0)
                        with open('token.pickle', 'wb') as token:
                            pickle.dump(creds, token)
            
            if creds:
                service = build('drive', 'v3', credentials=creds)
                
                file_metadata = {
                    'name': merged_pdf,
                    'parents': [GDRIVE_FOLDER_ID]
                }
                
                media = MediaFileUpload(merged_pdf, mimetype='application/pdf')
                file = service.files().create(
                    body=file_metadata,
                    media_body=media,
                    fields='id, webViewLink'
                ).execute()
                
                print(f"  [OK] Uploaded: {file.get('webViewLink')}")
        
        except Exception as e:
            print(f"[!] Google Drive upload failed: {e}")
    
    print("\n" + "="*70)
    print("COMPLETE!")
    print("="*70)
    print(f"\nGenerated: {merged_pdf}")
    print()

if __name__ == "__main__":
    main()