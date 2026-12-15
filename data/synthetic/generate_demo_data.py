"""Synthetic demonstration dataset CLI.

Convenience wrapper around the API seeder so the data pipeline is addressable
from the repository's data/ directory (and from CI):

    python data/synthetic/generate_demo_data.py            # default 1200 resources
    python data/synthetic/generate_demo_data.py --n 200 --seed 42
"""
import argparse
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[2] / "services" / "api"
sys.path.insert(0, str(API_DIR))

from app.db import SessionLocal  # noqa: E402
from app.seed import generate    # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate FICO synthetic demo data")
    parser.add_argument("--n", type=int, default=1200, help="number of resources")
    parser.add_argument("--seed", type=int, default=20260101, help="deterministic seed")
    args = parser.parse_args()

    with SessionLocal() as db:
        stats = generate(db, n_resources=args.n, seed=args.seed)
    print("synthetic demonstration data generated:")
    for key, value in stats.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
