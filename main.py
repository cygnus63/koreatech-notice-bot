"""코리아텍 포털 공지 텔레그램 봇 실행 진입점: `python main.py`."""

import asyncio
import logging

import httpx
import telegram

from notice_bot.config import BOARDS, load_settings
from notice_bot.monitor import monitor_boards


async def main() -> None:
    settings = load_settings()
    async with telegram.Bot(token=settings.token) as bot:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            await monitor_boards(client, bot, settings.chat_id, BOARDS, settings.data_dir)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    # httpx/httpcore는 INFO에서 요청 URL을 기록하는데, 텔레그램 API URL에는 봇 토큰이 들어 있다.
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
