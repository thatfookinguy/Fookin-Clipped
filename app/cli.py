#!/usr/bin/env python3
"""
Fookin Clipped CLI – quick job submit / status / list from the terminal.
"""

import argparse
import asyncio
import json
import sys
from typing import Optional

import httpx

DEFAULT_BASE = "http://127.0.0.1:8741"


async def cmd_health(base: str):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{base}/health")
        r.raise_for_status()
        print(json.dumps(r.json(), indent=2))


async def cmd_create(base: str, title: str, prompt: str, style: str, scenes: int, resolution: str):
    payload = {
        "title": title,
        "prompt": prompt,
        "style": style,
        "max_scenes": scenes,
        "resolution": resolution,
        "priority": 10,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{base}/jobs", json=payload)
        r.raise_for_status()
        data = r.json()
        print(f"Job created: {data['id']}")
        print(json.dumps(data, indent=2, default=str))


async def cmd_status(base: str, job_id: str):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{base}/jobs/{job_id}")
        r.raise_for_status()
        print(json.dumps(r.json(), indent=2, default=str))


async def cmd_list(base: str, limit: int):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{base}/jobs", params={"limit": limit})
        r.raise_for_status()
        jobs = r.json()
        for j in jobs:
            print(f"{j['id'][:8]}  {j['status']:12}  {j.get('progress', 0):.0%}  {j['title']}")


async def cmd_queue(base: str):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{base}/queue/status")
        r.raise_for_status()
        print(json.dumps(r.json(), indent=2))


async def cmd_watch(base: str, job_id: str, interval: float = 3.0):
    async with httpx.AsyncClient(timeout=10) as client:
        while True:
            r = await client.get(f"{base}/jobs/{job_id}")
            r.raise_for_status()
            j = r.json()
            status = j["status"]
            progress = j.get("progress") or 0
            print(f"\r{status:12} {progress:.0%}  {j.get('error_message') or ''}", end="", flush=True)
            if status in ("completed", "failed", "cancelled"):
                print()
                if status == "completed" and j.get("video_path"):
                    print(f"Video: {j['video_path']}")
                    print(f"Download: {base}/jobs/{job_id}/video")
                break
            await asyncio.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description="Fookin Clipped CLI")
    parser.add_argument("--base", default=DEFAULT_BASE, help="API base URL")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("health", help="Health check")

    p_create = sub.add_parser("create", help="Create a production job")
    p_create.add_argument("title")
    p_create.add_argument("prompt")
    p_create.add_argument("--style", default="cinematic, clean, professional")
    p_create.add_argument("--scenes", type=int, default=6)
    p_create.add_argument("--resolution", default="1920x1080")

    p_status = sub.add_parser("status", help="Job status")
    p_status.add_argument("job_id")

    p_list = sub.add_parser("list", help="List jobs")
    p_list.add_argument("--limit", type=int, default=20)

    sub.add_parser("queue", help="Queue statistics")

    p_watch = sub.add_parser("watch", help="Watch job until done")
    p_watch.add_argument("job_id")
    p_watch.add_argument("--interval", type=float, default=3.0)

    args = parser.parse_args()

    async def run():
        if args.cmd == "health":
            await cmd_health(args.base)
        elif args.cmd == "create":
            await cmd_create(args.base, args.title, args.prompt, args.style, args.scenes, args.resolution)
        elif args.cmd == "status":
            await cmd_status(args.base, args.job_id)
        elif args.cmd == "list":
            await cmd_list(args.base, args.limit)
        elif args.cmd == "queue":
            await cmd_queue(args.base)
        elif args.cmd == "watch":
            await cmd_watch(args.base, args.job_id, args.interval)

    try:
        asyncio.run(run())
    except httpx.HTTPError as e:
        print(f"HTTP error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
