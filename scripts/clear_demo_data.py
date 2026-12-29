"""
Clear demo data.

Removes only documents tagged `demo: True` from the alerts, queue_snapshots,
suspicious_reports, and tracking_events collections, and resets zone counts that
came from the demo. User accounts and
real (non-demo) data are not touched.

Run: python scripts/clear_demo_data.py
"""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.db import connect_db, close_db
from scripts.seed_demo_data import wipe_demo


async def main():
    print("Clearing demo-tagged data only (real data preserved)...")
    await connect_db()

    removed = await wipe_demo()
    for coll, count in removed.items():
        print(f"  {coll}: removed {count}")
    total = sum(removed.values())

    print(f"\n✅ Removed {total} demo documents.")
    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
