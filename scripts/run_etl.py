"""
Run the ETL pipeline.

Usage:
    python scripts/run_etl.py
    python scripts/run_etl.py --data-dir data/synthetic
    python scripts/run_etl.py --dry-run
"""

import argparse
import sys
import os
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.etl.pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser(description="Load construction data via ETL pipeline")
    parser.add_argument("--data-dir", default="data/synthetic", help="CSV directory")
    parser.add_argument("--dry-run", action="store_true", help="Run checks only, skip DB writes")
    parser.add_argument("--append", action="store_true", help="Add data without clearing existing tables")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    if not data_dir.exists():
        print(f"Error: data directory not found: {data_dir}")
        sys.exit(1)

    session = SessionLocal()
    try:
        result = run_pipeline(data_dir, session, dry_run=args.dry_run, append=args.append)
        if result.errors:
            print(f"\nErrors: {result.errors}")
            sys.exit(1)
    finally:
        session.close()


if __name__ == "__main__":
    main()
