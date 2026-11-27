"""Run a checkpointed native replay while the application is running."""

import argparse
import os
from pathlib import Path

import requests


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", choices=("development", "experiment"), default="development")
    parser.add_argument("--sessions", type=int)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--resume")
    args = parser.parse_args()
    token = os.getenv("INTENT_ADMIN_TOKEN") or Path("data/admin-token").read_text().strip()
    result = requests.post("http://127.0.0.1:3210/v1/replays", headers={"Authorization": f"Bearer {token}"}, json={
        "environment": args.environment, "sessions": args.sessions or (24 if args.environment == "development" else 8000),
        "seed": args.seed, "resume": args.resume,
    }, timeout=15)
    if not result.ok:
        raise SystemExit(result.text)
    print(result.json()["id"])


if __name__ == "__main__":
    main()
