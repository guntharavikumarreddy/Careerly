FROM node:24-bookworm-slim AS build
WORKDIR /build
COPY frontend/package*.json .
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt "psycopg[binary]>=3.2,<4"
COPY backend/app app
COPY backend/openings.json .
COPY --from=build /build/dist /srv/frontend/dist
RUN useradd -m careerly && mkdir /data && chown careerly /data
USER careerly
EXPOSE 8421
VOLUME /data
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8421","--no-access-log"]
