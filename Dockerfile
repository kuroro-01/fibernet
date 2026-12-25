FROM python:3.15.3-slim-trixie

RUN useradd --create-home app
WORKDIR /app

# Cài thư viện trước khi chép mã, để sửa mã không phải tải lại thư viện.
COPY pyproject.toml ./
RUN mkdir src && pip install --no-cache-dir -e .

COPY .streamlit .streamlit
COPY data data
COPY src src

USER app
