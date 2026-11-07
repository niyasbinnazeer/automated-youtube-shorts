#!/usr/bin/env bash
# ==============================================================================
# Autonomous YouTube Shorts - Background Scheduler Starter
# Runs the pipeline every 4 hours (3x/day) to find deals, render Shorts,
# upload as UNLISTED to YouTube, and update your Google Sheet.
# ==============================================================================

cd "$(dirname "$0")"

echo "========================================================"
echo "🚀 STARTING AUTONOMOUS 3x/DAY SHORTS SCHEDULER"
echo "========================================================"
echo "Logs will be streamed to scheduler.log"
echo "To monitor in real time: tail -f scheduler.log"
echo "To stop: pkill -f scheduler.py"
echo "========================================================"

nohup .venv/bin/python3 scheduler.py --interval-minutes 240 --upload > scheduler.log 2>&1 &

PID=$!
echo "✓ Scheduler started successfully in background (PID: $PID)"
echo "Check your Google Sheet after each scheduled run!"

