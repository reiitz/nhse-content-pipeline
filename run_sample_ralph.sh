#!/bin/bash
# run_sample_ralph.sh - Overnight batch runner for content pipeline
#
# Runs all 6 stages sequentially. Embed and judge stages loop in batches
# of 50 with checkpoints between each batch.
#
# Safety features:
#   - 8-hour time limit
#   - Create STOP.txt to halt gracefully between batches
#   - 10s sleep between batches (rate limit breathing room)
#   - Timestamped log file
#
# Prerequisites:
#   export GOOGLE_API_KEY="your-key"
#   export ANTHROPIC_API_KEY="your-key"
#
# Usage:
#   bash run_sample_ralph.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

LOG_FILE="sample_pipeline_$(date +%Y%m%d_%H%M%S).log"
MAX_HOURS=8
START_TIME=$(date +%s)
STOP_FILE="$SCRIPT_DIR/STOP.txt"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"
}

check_time() {
    local elapsed=$(( ($(date +%s) - START_TIME) / 3600 ))
    if [ "$elapsed" -ge "$MAX_HOURS" ]; then
        log "TIME LIMIT: ${MAX_HOURS}h reached. Stopping. Resume by re-running this script."
        exit 0
    fi
}

check_stop() {
    if [ -f "$STOP_FILE" ]; then
        log "STOP.txt found. Stopping gracefully. Resume by re-running this script."
        rm "$STOP_FILE"
        exit 0
    fi
}

# Check API keys
if [ -z "$GOOGLE_API_KEY" ]; then
    log "ERROR: GOOGLE_API_KEY not set. Export it first."
    exit 1
fi
if [ -z "$ANTHROPIC_API_KEY" ]; then
    log "ERROR: ANTHROPIC_API_KEY not set. Export it first."
    exit 1
fi

log "Starting pipeline run. Log: $LOG_FILE"
log "Time limit: ${MAX_HOURS}h | Batch size: 50 | Stop file: STOP.txt"

# ─── Stage 1: Load ───
log "=== STAGE: LOAD ==="
python3 run_from_sample.py load 2>&1 | tee -a "$LOG_FILE"
if [ ${PIPESTATUS[0]} -ne 0 ]; then
    log "ERROR: Load stage failed."
    exit 1
fi
log "Load complete."

# ─── Stage 2: Embed (batched) ───
log "=== STAGE: EMBED ==="
while true; do
    check_time
    check_stop
    python3 run_from_sample.py embed 2>&1 | tee -a "$LOG_FILE"
    RESULT=${PIPESTATUS[0]}
    if [ $RESULT -eq 0 ]; then
        log "Embed complete."
        break
    elif [ $RESULT -eq 1 ]; then
        log "Embed batch done, sleeping 10s..."
        sleep 10
    else
        log "ERROR: Embed stage failed with exit code $RESULT."
        exit 1
    fi
done

# ─── Stage 3: Categorize ───
log "=== STAGE: CATEGORIZE ==="
check_time
python3 run_from_sample.py categorize 2>&1 | tee -a "$LOG_FILE"
if [ ${PIPESTATUS[0]} -ne 0 ]; then
    log "ERROR: Categorize stage failed."
    exit 1
fi
log "Categorize complete."

# ─── Stage 4: Dedup ───
log "=== STAGE: DEDUP ==="
check_time
python3 run_from_sample.py dedup 2>&1 | tee -a "$LOG_FILE"
if [ ${PIPESTATUS[0]} -ne 0 ]; then
    log "ERROR: Dedup stage failed."
    exit 1
fi
log "Dedup complete."

# ─── Stage 5: Judge (batched) ───
log "=== STAGE: JUDGE ==="
while true; do
    check_time
    check_stop
    python3 run_from_sample.py judge 2>&1 | tee -a "$LOG_FILE"
    RESULT=${PIPESTATUS[0]}
    if [ $RESULT -eq 0 ]; then
        log "Judge complete."
        break
    elif [ $RESULT -eq 1 ]; then
        log "Judge batch done, sleeping 10s..."
        sleep 10
    else
        log "ERROR: Judge stage failed with exit code $RESULT."
        exit 1
    fi
done

# ─── Stage 6: Export ───
log "=== STAGE: EXPORT ==="
python3 run_from_sample.py export 2>&1 | tee -a "$LOG_FILE"
if [ ${PIPESTATUS[0]} -ne 0 ]; then
    log "ERROR: Export stage failed."
    exit 1
fi
log "Export complete."

log "=== ALL STAGES COMPLETE ==="
log "Results: sample_pipeline_results.json"
log "Database: sample_pipeline.db"
