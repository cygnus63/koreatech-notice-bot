"""포털 게시판 HTML을 공지 목록으로 변환한다."""

from collections.abc import Iterator
from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from bs4.element import Tag

from .config import BASE_URL

LOGIN_REQUIRED_TEXT = '로그인이 필요한 서비스'


class PortalLoginRequiredError(ValueError):
    """포털이 공지 목록 대신 로그인 요구 페이지를 반환한 경우."""


@dataclass(frozen=True)
class Notice:
    """게시판 목록의 공지 한 건."""

    num: str
    title: str
    category: str
    author: str
    views: str
    url: str


def parse_notices(html: str, board_name: str) -> Iterator[Notice]:
    """게시판 HTML에서 공지를 차례로 꺼낸다.

    목록 표가 없으면 즉시 예외를 던진다. 각 행은 꺼낼 때 파싱하므로,
    중간 행이 잘못되어도 그 앞의 공지는 이미 처리된 뒤에 ValueError가 난다.
    """
    soup = BeautifulSoup(html, 'html.parser')
    table = soup.select_one('table#boardTypeList')
    tbody = table.find('tbody') if table else None
    if tbody is None:
        if LOGIN_REQUIRED_TEXT in html:
            raise PortalLoginRequiredError(
                f"{board_name}: 포털 로그인이 필요합니다. 인증된 세션 없이는 조회할 수 없습니다.")
        raise ValueError(f"{board_name}: 공지 목록을 찾을 수 없습니다.")

    rows = tbody.select('tr[data-name="post_list"]')
    return (parse_row(row) for row in rows)


def parse_row(row: Tag) -> Notice:
    """게시판 목록의 한 행을 Notice로 변환한다."""
    category_td = row.select_one('td.bc-s-prefix')
    title_td = row.select_one('td.bc-s-title')
    author_td = row.select_one('td.bc-s-cre_user_name')
    views_td = row.select_one('td.bc-s-visit_cnt')
    num_td = row.select_one('td.bc-s-post_seq')
    post_path = row.get('data-url')
    if any(cell is None for cell in (title_td, author_td, views_td, num_td)) or not post_path:
        raise ValueError('포털 공지의 필수 항목을 찾을 수 없습니다.')

    return Notice(
        num=num_td.get_text(strip=True),
        title=title_td.get_text(strip=True),
        category=category_td.get_text(strip=True) if category_td else "카테고리 없음",
        author=author_td.get_text(strip=True),
        views=views_td.get_text(strip=True),
        url=urljoin(BASE_URL, post_path),
    )
