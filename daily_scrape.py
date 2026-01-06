#!/usr/bin/env python3
"""
Daily incremental scrape - builds up weekly data
Scrapes last 30 days, sorts into week buckets, dedupes
"""
from datetime import datetime, timedelta
import json
from pathlib import Path
import os
import sys
from dotenv import load_dotenv

# Import scraper
import scraper

load_dotenv()

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_week_boundaries(date=None):
    """Get Monday-Sunday for a given date (or today)"""
    if date is None:
        date = datetime.now()
    
    monday = date - timedelta(days=date.weekday())
    monday = monday.replace(hour=0, minute=0, second=0, microsecond=0)
    sunday = monday + timedelta(days=6, hours=23, minutes=59, seconds=59)
    
    return monday, sunday

def get_week_key(monday):
    """Get ISO week key like '2025-W01'"""
    return monday.strftime("%Y-W%U")

def is_week_complete(week_data, week_end_date):
    """
    Determine if a week is complete:
    - Week has ended (week_end < now)
    - We've scraped since the week ended
    """
    now = datetime.now()
    week_end = datetime.fromisoformat(week_data['end'])
    
    # Week hasn't ended yet
    if week_end >= now:
        return False
    
    # Week ended, check if we've scraped since then
    if week_data.get('scraped_at'):
        last_scrape = datetime.fromisoformat(week_data['scraped_at'])
        # We scraped after the week ended
        if last_scrape > week_end:
            return True
    
    return False

# =============================================================================
# MAIN DAILY SCRAPE
# =============================================================================

def daily_scrape(brand_domain):
    """Daily scrape that accumulates weekly data"""
    filename = f"{brand_domain.replace('.', '_')}_weekly_data.json"
    
    today = datetime.now()
    current_monday, current_sunday = get_week_boundaries(today)
    
    print(f"\n{'='*60}")
    print(f"DAILY SCRAPE: {brand_domain}")
    print(f"Date: {today.strftime('%Y-%m-%d %H:%M')}")
    print('='*60)
    
    # Load existing data
    if Path(filename).exists():
        with open(filename) as f:
            data = json.load(f)
    else:
        data = {"company": {}, "weeks": {}}
        print("[*] First run - will backfill historical data")
    
    # Scrape last 30 days (TP limit: 10 pages)
    max_pages = int(os.getenv('MAX_PAGES', 10))
    print(f"\n[*] Scraping last 30 days from Trustpilot (max {max_pages} pages)...")
    new_data = scraper.scrape_brand(brand_domain, max_pages=max_pages)
    
    if not new_data:
        print("[!] Scrape failed")
        return None
    
    print(f"[*] Retrieved {len(new_data['reviews'])} reviews")
    
    # Find date range of scraped reviews
    if new_data['reviews']:
        dates = [datetime.fromisoformat(r['dates']['publishedDate'].replace('Z', '')) 
                 for r in new_data['reviews']]
        oldest_review = min(dates)
        newest_review = max(dates)
        print(f"[*] Review date range: {oldest_review.date()} to {newest_review.date()}")
    
    # Sort reviews into week buckets
    weeks_touched = set()
    for review in new_data['reviews']:
        pub_date = datetime.fromisoformat(review['dates']['publishedDate'].replace('Z', ''))
        
        # Get week boundaries for this review
        week_monday, week_sunday = get_week_boundaries(pub_date)
        week_key = get_week_key(week_monday)
        weeks_touched.add(week_key)
        
        # Initialize week if needed
        if week_key not in data['weeks']:
            data['weeks'][week_key] = {
                "start": week_monday.isoformat(),
                "end": week_sunday.isoformat(),
                "reviews": [],
                "scraped_at": None,
                "complete": False
            }
        
        # Check for duplicates
        existing_ids = {r['id'] for r in data['weeks'][week_key]['reviews']}
        if review['id'] not in existing_ids:
            data['weeks'][week_key]['reviews'].append(review)
    
    # Update scrape timestamps for touched weeks
    for week_key in weeks_touched:
        data['weeks'][week_key]['scraped_at'] = today.isoformat()
        
        # Check if week is now complete
        was_complete = data['weeks'][week_key]['complete']
        data['weeks'][week_key]['complete'] = is_week_complete(
            data['weeks'][week_key],
            datetime.fromisoformat(data['weeks'][week_key]['end'])
        )
        
        if not was_complete and data['weeks'][week_key]['complete']:
            print(f"  Week {week_key}: Marked as COMPLETE")
        
        review_count = len(data['weeks'][week_key]['reviews'])
        status = "[DONE]" if data['weeks'][week_key]['complete'] else "[PROGRESS]" 
        print(f"  {status} Week {week_key}: {review_count} reviews")
    
    # Update company metadata
    data['company'] = new_data['company']
    data['last_updated'] = today.isoformat()
    
    # Cleanup: keep only last 3 weeks (for safety margin)
    all_weeks = sorted(data['weeks'].keys(), reverse=True)
    if len(all_weeks) > 3:
        for old_week in all_weeks[3:]:
            print(f"  Removing old week: {old_week}")
            del data['weeks'][old_week]
    
    # Save
    with open(filename, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"\n[OK] Data saved to {filename}")
    
    # Summary
    complete_weeks = [k for k, v in data['weeks'].items() if v['complete']]
    incomplete_weeks = [k for k, v in data['weeks'].items() if not v['complete']]
    
    print(f"\nStored weeks:")
    print(f"  Complete: {len(complete_weeks)} - {complete_weeks}")
    print(f"  In progress: {len(incomplete_weeks)} - {incomplete_weeks}")
    
    return data

# =============================================================================
# MAIN
# =============================================================================

def main():
    brands = os.getenv('BRANDS', '').split(',')
    
    if not brands or brands == ['']:
        print("[!] No brands found in .env file")
        return
    
    for brand in brands:
        brand = brand.strip()
        if brand:
            try:
                daily_scrape(brand)
            except Exception as e:
                print(f"\n[!] Error scraping {brand}: {e}")
                import traceback
                traceback.print_exc()

if __name__ == "__main__":
    main()