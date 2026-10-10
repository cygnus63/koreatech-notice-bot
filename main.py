import asyncio
import logging
import os
import time
from urllib.parse import urljoin

import httpx
import telegram
from bs4 import BeautifulSoup
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
interval = 1800  # 30분 = 1800초

BASE_URL = "https://portal.koreatech.ac.kr"

URLS = [
    ('일반공지', BASE_URL + '/ctt/bb/bulletin?b=14'),
    ('장학공지', BASE_URL + '/ctt/bb/bulletin?b=15'),
    ('학사공지', BASE_URL + '/ctt/bb/bulletin?b=16'),
    # ('현장실습공지', BASE_URL + '/ctt/bb/bulletin?b=151')
]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

postNumDir = {
    '일반공지': os.path.join(BASE_DIR, 'postNum_ilban.txt'),
    '장학공지': os.path.join(BASE_DIR, 'postNum_scholar.txt'),
    '학사공지': os.path.join(BASE_DIR, 'postNum_barchelor.txt'),
    # '현장실습공지': os.path.join(BASE_DIR, 'postNum_IPP.txt')
}


class PortalLoginRequiredError(ValueError):
    """포털이 공지 목록 대신 로그인 요구 페이지를 반환한 경우."""


async def sendTG(bot, chat_id, type, link, title, views):
    buttons = [
        [
            telegram.InlineKeyboardButton(f'조회수: {views}', callback_data='noop'),
            telegram.InlineKeyboardButton('자세히 보기', url=link),
        ]
    ]
    reply_markup = telegram.InlineKeyboardMarkup(buttons)

    await bot.send_message(
        chat_id=chat_id,
        text=f'[{type}]\n{title}',
        reply_markup=reply_markup,
    )


async def check_notices(noticeType, url, client, bot, chat_id):
    response = await client.get(url)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, 'html.parser')
    board = soup.select_one('table#boardTypeList')
    tbody = board.find('tbody') if board else None
    if tbody is None:
        if '로그인이 필요한 서비스' in response.text:
            raise PortalLoginRequiredError(
                f"{noticeType}: 포털 로그인이 필요합니다. 인증된 세션 없이는 조회할 수 없습니다.")
        raise ValueError(f"{noticeType}: 공지 목록을 찾을 수 없습니다.")

    for post in tbody.select('tr[data-name="post_list"]'):
        category, title, author, views, num, post_url = getInfo(post)
        if await asyncio.to_thread(is_sent, noticeType, num):
            continue
        printInfo(noticeType, category, title, author, views, num, post_url)
        await sendTG(bot, chat_id, noticeType, post_url, title, views)
        # 전송에 성공한 공지만 기록하여 실패한 알림은 다음 확인 때 재시도한다.
        await asyncio.to_thread(saveInfo, noticeType, num)


# 기존 게시판별 독립 루프 (동시 실행 방식)
# async def notice(noticeType, url, client, bot, chat_id):
#     while True:
#         try:
#             await check_notices(noticeType, url, client, bot, chat_id)
#         except (httpx.HTTPError, telegram.error.TelegramError, ValueError,
#                 AttributeError, OSError) as exc:
#             # 예외 문자열에는 요청 URL과 토큰이 포함될 수 있으므로 종류만 기록한다.
#             logger.error("%s 확인/전송 실패 (%s); 다음 주기에 재시도합니다.",
#                          noticeType, type(exc).__name__)
#         await asyncio.sleep(interval)


async def monitor_notices(client, bot, chat_id):
    while True:
        for noticeType, url in URLS:
            try:
                await check_notices(noticeType, url, client, bot, chat_id)
            except PortalLoginRequiredError:
                logger.error("%s 확인 실패: 포털 로그인이 필요합니다. "
                             "인증된 세션 없이는 조회할 수 없습니다.", noticeType)
            except Exception as exc:
                # 한 게시판의 오류가 나머지 게시판 확인을 막지 않도록 한다.
                # 요청 URL과 토큰 노출을 피하기 위해 예외 종류만 기록한다.
                logger.error("%s 확인/전송 실패 (%s); 다음 주기에 재시도합니다.",
                             noticeType, type(exc).__name__)
        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 공지 확인 주기 완료. {interval}초 후 재탐색", flush=True)
        await asyncio.sleep(interval)


def is_sent(noticeType, num):
    file_path = postNumDir[noticeType]
    try:
        with open(file_path, encoding='utf-8') as file:
            return any(line.split(' - ', 1)[0].strip() == num for line in file)
    except FileNotFoundError:
        return False


def saveInfo(noticeType, num):
    file_path = postNumDir[noticeType]
    current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    with open(file_path, 'a', encoding='utf-8') as file:
        file.write(f"{num} - {current_time}\n")


def printInfo(noticeType, category, title, author, views, num, post_url):
    print(f"유형: {noticeType}")
    print(f"번호: {num}")
    print(f"분류: {category}")
    print(f"제목: {title}")
    print(f"작성자: {author}")
    print(f"조회수: {views}")
    print(f"URL: {post_url}")
    print("\n")


def getInfo(post):
    category_td = post.select_one('td.bc-s-prefix')
    title_td = post.select_one('td.bc-s-title')
    author_td = post.select_one('td.bc-s-cre_user_name')
    views_td = post.select_one('td.bc-s-visit_cnt')
    num_td = post.select_one('td.bc-s-post_seq')
    post_path = post.get('data-url')
    if any(cell is None for cell in (title_td, author_td, views_td, num_td)) or not post_path:
        raise ValueError('포털 공지의 필수 항목을 찾을 수 없습니다.')

    category = category_td.get_text(strip=True) if category_td else "카테고리 없음"
    title = title_td.get_text(strip=True)
    author = author_td.get_text(strip=True)
    views = views_td.get_text(strip=True)
    num = num_td.get_text(strip=True)

    post_url = urljoin(BASE_URL, post_path)

    return category, title, author, views, num, post_url


async def main():
    load_dotenv()
    token = os.getenv("TELEGRAM_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise ValueError("TELEGRAM_TOKEN 또는 TELEGRAM_CHAT_ID 환경 변수가 설정되지 않았습니다. .env 파일을 확인해 주세요.")

    async with telegram.Bot(token=token) as bot:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            # 기존 동시 실행 방식:
            # async with asyncio.TaskGroup() as tasks:
            #     for noticeType, url in URLS:
            #         tasks.create_task(notice(noticeType, url, client, bot, chat_id))
            await monitor_notices(client, bot, chat_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
