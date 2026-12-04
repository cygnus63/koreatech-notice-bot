"""게시판을 주기적으로 확인하고 새 공지를 전송한다."""

import asyncio
import logging
import time
from collections.abc import Iterable
from pathlib import Path
from typing import NoReturn

import httpx
import telegram

from .config import CHECK_INTERVAL, Board
from .notifier import send_notice
from .parser import Notice, PortalLoginRequiredError, parse_notices
from .storage import SentPostStore

logger = logging.getLogger(__name__)


async def check_board(board: Board, store: SentPostStore, client: httpx.AsyncClient,
                      bot: telegram.Bot, chat_id: str) -> None:
    """게시판 하나를 조회해 아직 보내지 않은 공지를 전송한다."""
    response = await client.get(board.url)
    response.raise_for_status()
    for notice in parse_notices(response.text, board.name):
        if await asyncio.to_thread(store.is_sent, notice.num):
            continue
        print_notice(board.name, notice)
        await send_notice(bot, chat_id, board.name, notice)
        # 전송에 성공한 공지만 기록하여 실패한 알림은 다음 확인 때 재시도한다.
        await asyncio.to_thread(store.mark_sent, notice.num)


async def monitor_boards(client: httpx.AsyncClient, bot: telegram.Bot, chat_id: str,
                         boards: Iterable[Board], data_dir: Path,
                         interval: float = CHECK_INTERVAL) -> NoReturn:
    """게시판을 차례로 확인한 뒤 interval초 쉬기를 반복한다."""
    targets = [(board, SentPostStore(data_dir / board.state_file)) for board in boards]
    while True:
        for board, store in targets:
            try:
                await check_board(board, store, client, bot, chat_id)
            except PortalLoginRequiredError:
                logger.error("%s 확인 실패: 포털 로그인이 필요합니다. "
                             "인증된 세션 없이는 조회할 수 없습니다.", board.name)
            except Exception as exc:
                # 한 게시판의 오류가 나머지 게시판 확인을 막지 않도록 한다.
                # 요청 URL과 토큰 노출을 피하기 위해 예외 종류만 기록한다.
                logger.error("%s 확인/전송 실패 (%s); 다음 주기에 재시도합니다.",
                             board.name, type(exc).__name__)
        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 공지 확인 주기 완료. {interval}초 후 재탐색", flush=True)
        await asyncio.sleep(interval)


def print_notice(board_name: str, notice: Notice) -> None:
    """새 공지 정보를 콘솔에 출력한다."""
    print(f"유형: {board_name}")
    print(f"번호: {notice.num}")
    print(f"분류: {notice.category}")
    print(f"제목: {notice.title}")
    print(f"작성자: {notice.author}")
    print(f"조회수: {notice.views}")
    print(f"URL: {notice.url}")
    print("\n")
