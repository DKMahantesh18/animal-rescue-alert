FROM node:22-bookworm-slim AS frontend-build
WORKDIR /build
COPY frontend/ ./
RUN npm ci
RUN VITE_HOSTED_DEMO=true npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 \
    FRONTEND_DIST_DIR=/srv/frontend \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1
WORKDIR /srv/backend
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
        torch==2.8.0 torchvision==0.23.0 \
    && pip install --no-cache-dir -r requirements.txt ultralytics==8.4.191
COPY backend/app/ ./app/
ADD --checksum=sha256:f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36 \
    https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt \
    /srv/backend/app/ml/model/yolov8n.pt
COPY --from=frontend-build /build/dist/ /srv/frontend/
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-10000}\""]
