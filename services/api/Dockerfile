FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
COPY requirements.txt .
# pip is removed after install: nothing can install packages at run time.
RUN pip install --no-cache-dir --no-compile -r requirements.txt && python -m pip uninstall -y pip setuptools wheel
COPY app.py .
USER 10001
EXPOSE 8000
# Traefik keeps idle connections for 90 s; uvicorn would close them after 5 s and the next request on
# such a connection got a 502 (D-070). So this side must outlive the router.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--timeout-keep-alive", "120"]
