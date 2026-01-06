#!/bin/bash
# Setup cron jobs

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_PATH=$(which python3)

echo "Setting up cron jobs..."
echo "Script directory: $SCRIPT_DIR"
echo "Python path: $PYTHON_PATH"
echo ""

# Remove existing cron jobs for this project
crontab -l 2>/dev/null | grep -v "daily_scrape.py" | grep -v "weekly_automation.py" | crontab -

# Add new cron jobs
(crontab -l 2>/dev/null; echo "# Trustpilot Reporter - Daily scrape at 10 AM") | crontab -
(crontab -l 2>/dev/null; echo "0 10 * * * cd $SCRIPT_DIR && $PYTHON_PATH daily_scrape.py >> daily.log 2>&1") | crontab -

(crontab -l 2>/dev/null; echo "# Trustpilot Reporter - Weekly report Monday 10:30 AM") | crontab -
(crontab -l 2>/dev/null; echo "30 10 * * 1 cd $SCRIPT_DIR && $PYTHON_PATH weekly_automation.py >> weekly.log 2>&1") | crontab -

echo "✓ Cron jobs installed!"
echo ""
echo "Schedule:"
echo "  Daily scrape:    Every day at 10:00 AM"
echo "  Weekly report:   Monday at 10:30 AM"
echo ""
echo "Logs:"
echo "  Daily:  $SCRIPT_DIR/daily.log"
echo "  Weekly: $SCRIPT_DIR/weekly.log"
echo ""
echo "To view cron jobs:"
echo "  crontab -l"
echo ""
echo "To remove:"
echo "  crontab -e  (then delete the lines)"