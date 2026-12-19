# Biên dịch spyrrow đã vá: thiếu bản này thì bộ giải không có pha nén.
FROM rust:1 AS rust
FROM python:3.13 AS spyrrow
COPY --from=rust /usr/local/rustup /usr/local/rustup
COPY --from=rust /usr/local/cargo /usr/local/cargo
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo PATH="/usr/local/cargo/bin:$PATH"
COPY scripts /build/scripts
# Bỏ ký tự xuống dòng kiểu Windows, vì mã có thể được tải lên từ máy Windows.
RUN sed -i 's/\r$//' /build/scripts/* && bash /build/scripts/build_spyrrow.sh /build/spyrrow

FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
COPY --from=spyrrow /build/spyrrow/dist /tmp/spyrrow
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir --force-reinstall --no-deps /tmp/spyrrow/*.whl
COPY . .
RUN useradd --no-create-home app
USER app
ENV PORT=8080 DAILY_SECONDS=1200 PYTHONDONTWRITEBYTECODE=1
CMD exec python web/server.py --solver cu --public --port "$PORT" --daily-seconds "$DAILY_SECONDS"
