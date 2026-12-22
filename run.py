from __future__ import annotations

import argparse
import sys

import uvicorn


def main() -> None:
    if getattr(sys, "frozen", False) and sys.argv[1:2] == ["--_yt-dlp"]:
        from yt_dlp import main as ytdlp_main

        ytdlp_main(sys.argv[2:])
        return

    parser = argparse.ArgumentParser(description="Run the video downloader web UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    if args.reload:
        if getattr(sys, "frozen", False):
            parser.error("--reload is only supported when running from source")
        uvicorn.run("app.main:app", host=args.host, port=args.port, reload=True)
    else:
        from app.main import app

        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
