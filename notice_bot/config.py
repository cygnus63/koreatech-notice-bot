"""게시판 목록, 주기, 환경 변수 등 봇 설정."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_URL = "https://portal.koreatech.ac.kr"
CHECK_INTERVAL = 1800  # 30분 = 1800초

# main.py가 있는 저장소 루트. DATA_DIR이 없으면 기존처럼 여기에 기록 파일을 둔다.
PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Board:
    """감시할 공지 게시판."""

    name: str
    url: str
    state_file: str  # 전송한 게시글 번호를 기록하는 파일 이름


BOARDS: tuple[Board, ...] = (
    Board('일반공지', BASE_URL + '/ctt/bb/bulletin?b=14', 'postNum_ilban.txt'),
    Board('장학공지', BASE_URL + '/ctt/bb/bulletin?b=15', 'postNum_scholar.txt'),
    Board('학사공지', BASE_URL + '/ctt/bb/bulletin?b=16', 'postNum_barchelor.txt'),
    # 포털 로그인이 필요해 비활성화:
    # Board('현장실습공지', BASE_URL + '/ctt/bb/bulletin?b=151', 'postNum_IPP.txt'),
)


@dataclass(frozen=True)
class Settings:
    """실행에 필요한 환경 변수 값."""

    token: str = field(repr=False)  # 로그 등에 토큰이 찍히지 않도록 repr에서 제외
    chat_id: str
    data_dir: Path


def data_dir_from_env() -> Path:
    """DATA_DIR 환경 변수의 경로를 반환한다. 비어 있으면 저장소 루트."""
    value = os.getenv("DATA_DIR")
    return Path(value) if value else PROJECT_ROOT


def load_settings() -> Settings:
    """.env와 환경 변수에서 설정을 읽고, 기록 디렉터리를 만든다."""
    load_dotenv()
    token = os.getenv("TELEGRAM_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise ValueError("TELEGRAM_TOKEN 또는 TELEGRAM_CHAT_ID 환경 변수가 설정되지 않았습니다. .env 파일을 확인해 주세요.")

    data_dir = data_dir_from_env()
    data_dir.mkdir(parents=True, exist_ok=True)
    return Settings(token=token, chat_id=chat_id, data_dir=data_dir)
