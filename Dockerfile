FROM python:3.12.8-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DATA_DIR=/app/data

WORKDIR /app

# 의존성 레이어를 먼저 설치해 소스 변경 시 캐시를 재사용
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 전송한 게시글 번호(postNum_*.txt)는 이 디렉터리에 저장되며 (compose에서 호스트 ./data 를 마운트)
RUN mkdir -p /app/data

CMD ["python", "main.py"]
