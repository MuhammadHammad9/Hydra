FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
COPY requirements.txt .
# pip is removed after install: nothing can install packages at run time.
# --no-compile keeps .pyc files out to make the image smaller (T-038); one replica, so the
# slightly slower start does not affect scaling.
RUN pip install --no-cache-dir --no-compile -r requirements.txt && python -m pip uninstall -y pip setuptools wheel
COPY app.py admin_auth.py board_rules.py board_cluster.py board_incidents.py bot_crew.py ./
COPY static ./static
USER 10001
EXPOSE 8000
# No access log: one line per request is against D-030, and old links may still carry ?key=
# (FR-H-07; the key itself moved to a login and a header, D-056).
# An open /events stream never ends by itself, so without a limit uvicorn waits for it forever on
# SIGTERM and Kubernetes has to SIGKILL the pod after its grace period. 3 s, then the streams are
# cancelled and the projector reconnects to the new pod (D-055).
# Traefik keeps idle connections for 90 s; uvicorn would close them after 5 s and the next request on
# such a connection got a 502 (D-070). So this side must outlive the router.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--timeout-graceful-shutdown", "3", "--timeout-keep-alive", "120"]
