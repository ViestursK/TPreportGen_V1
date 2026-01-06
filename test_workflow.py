#!/usr/bin/env python3
"""
Test the workflow manually with REAL-TIME output
"""
import subprocess
import time
import sys
from datetime import datetime

def run_script_realtime(script_name):
    """Run a Python script and show output in real-time"""
    print(f"\n{'='*70}")
    print(f"RUNNING: {script_name}")
    print(f"Time: {datetime.now().strftime('%H:%M:%S')}")
    print('='*70)
    
    # Run with real-time output (no buffering)
    process = subprocess.Popen(
        [sys.executable, script_name],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,  # Line buffered
        universal_newlines=True
    )
    
    # Print output line by line as it comes
    for line in process.stdout:
        print(line, end='')
    
    process.wait()
    return process.returncode == 0

def main():
    print("\n" + "="*70)
    print("TESTING WORKFLOW - REAL-TIME OUTPUT")
    print(f"Using Python: {sys.executable}")
    print("="*70)
    
    # Test 1: First daily scrape
    print("\n[TEST 1] First daily scrape (backfill historical data)")
    if not run_script_realtime('daily_scrape.py'):
        print("[!] Daily scrape failed (but may have partial success)")
    
    print("\n[*] Waiting 5 seconds...")
    time.sleep(5)
    
    # Test 2: Second daily scrape
    print("\n[TEST 2] Second daily scrape (incremental)")
    if not run_script_realtime('daily_scrape.py'):
        print("[!] Daily scrape failed (but may have partial success)")
    
    print("\n[*] Waiting 5 seconds...")
    time.sleep(5)
    
    # Test 3: Generate weekly report
    print("\n[TEST 3] Generate weekly report")
    if not run_script_realtime('weekly_automation.py'):
        print("[!] Weekly automation failed (but may have partial success)")
    
    print("\n" + "="*70)
    print("TEST COMPLETE!")
    print("="*70)
    print("\nCheck generated files:")
    subprocess.run('dir *_weekly_data.json *_report_*.pdf 2>nul', shell=True)

if __name__ == "__main__":
    main()