FROM python:3.12-slim

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY api api
COPY migrations migrations
COPY alembic.ini alembic.ini
COPY asgi.py boot.sh ./

EXPOSE 5000
CMD ./boot.sh
