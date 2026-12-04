"""게시판별로 이미 전송한 게시글 번호를 파일에 기록한다.

파일 형식은 한 줄에 `<번호> - <YYYY-mm-dd HH:MM:SS>`이다.
"""

import time
from pathlib import Path


class SentPostStore:
    """게시판 하나의 전송 기록 파일."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def is_sent(self, num: str) -> bool:
        """게시글 번호가 이미 기록되어 있는지 확인한다."""
        try:
            with open(self.path, encoding='utf-8') as file:
                return any(line.split(' - ', 1)[0].strip() == num for line in file)
        except FileNotFoundError:
            return False

    def mark_sent(self, num: str) -> None:
        """게시글 번호를 현재 시각과 함께 기록한다."""
        current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        with open(self.path, 'a', encoding='utf-8') as file:
            file.write(f"{num} - {current_time}\n")
