#!/usr/bin/env bash
# Start the 24x7 news monitor (Mac/Linux). Keep this window open.
cd "$(dirname "$0")/.." && exec python -m newsroom.worker
