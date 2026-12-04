"""공지를 텔레그램 메시지로 만들어 보낸다."""

import telegram

from .parser import Notice


def format_message(board_name: str, notice: Notice) -> str:
    """메시지 본문: `[게시판 이름]` 다음 줄에 제목."""
    return f'[{board_name}]\n{notice.title}'


def build_keyboard(notice: Notice) -> telegram.InlineKeyboardMarkup:
    """조회수(누르면 아무 동작 없음)와 원문 링크 버튼 한 줄."""
    return telegram.InlineKeyboardMarkup([
        [
            telegram.InlineKeyboardButton(f'조회수: {notice.views}', callback_data='noop'),
            telegram.InlineKeyboardButton('자세히 보기', url=notice.url),
        ]
    ])


async def send_notice(bot: telegram.Bot, chat_id: str, board_name: str, notice: Notice) -> None:
    """공지 한 건을 채팅방에 보낸다."""
    await bot.send_message(
        chat_id=chat_id,
        text=format_message(board_name, notice),
        reply_markup=build_keyboard(notice),
    )
