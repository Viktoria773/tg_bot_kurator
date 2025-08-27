from __future__ import annotations

import asyncio
import logging

from run import main as run_main


def _start() -> None:
    try:
        asyncio.run(run_main())
    except (KeyboardInterrupt, SystemExit):
        logging.getLogger(__name__).info("Bot stopped")


if __name__ == "__main__":
    _start()
