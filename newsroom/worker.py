"""Background worker: runs the monitoring cycle every N minutes, 24x7.

Run:  python -m newsroom.worker            (keeps running)
      python -m newsroom.worker --once     (single cycle, then exit)
"""
from __future__ import annotations

import argparse
import logging
import signal
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler

from .config import load_settings
from .db import Database
from .pipeline import run_cycle

log = logging.getLogger("newsroom.worker")


def setup_logging(settings) -> None:
    settings.ensure_dirs()
    handlers = [logging.StreamHandler(sys.stdout),
                RotatingFileHandler(settings.logs_dir / "worker.log", maxBytes=2_000_000, backupCount=3,
                                    encoding="utf-8")]
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def job() -> None:
    settings = load_settings()
    db = Database(settings.db_path)
    try:
        report = run_cycle(settings, db)
        log.info(report.summary_bn())
    except Exception:  # never let the scheduler die
        log.exception("Monitoring cycle crashed")
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G Media AI Newsroom monitoring worker")
    parser.add_argument("--once", action="store_true", help="run one cycle and exit")
    args = parser.parse_args(argv)
    settings = load_settings()
    setup_logging(settings)
    log.info("Mode=%s, sources=%s, interval=%s min, paid AI allowed=%s, Telegram live=%s",
             settings.app_mode, settings.news_source_mode, settings.fetch_interval_minutes,
             settings.paid_ai_allowed, settings.telegram_live)
    if args.once:
        job()
        return 0

    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.interval import IntervalTrigger

    scheduler = BlockingScheduler(timezone=settings.timezone)
    scheduler.add_job(job, IntervalTrigger(minutes=settings.fetch_interval_minutes), id="monitor",
                      max_instances=1, coalesce=True, misfire_grace_time=120,
                      next_run_time=datetime.now(scheduler.timezone))

    def stop(*_):
        log.info("Stopping worker…")
        scheduler.shutdown(wait=False)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    scheduler.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
