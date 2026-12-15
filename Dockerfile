FROM node:24.15.0-bookworm-slim AS frontend

WORKDIR /frontend
COPY frontend_react/package.json frontend_react/package-lock.json ./
RUN npm ci
COPY frontend_react/ ./
RUN npm run build

FROM python:3.12-slim

WORKDIR /app

# Install system dependencies required for OpenCV and Audio processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first to leverage Docker cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


COPY backend/ ./backend/
COPY dev/ ./dev/
COPY frontend_html/ ./frontend_html/
COPY knowledge_base/ ./knowledge_base/
COPY --from=frontend /frontend/dist/ ./frontend_react/dist/

# Expose the port FastAPI runs on
EXPOSE 8000

# Start the application using Uvicorn
CMD ["python", "-m", "backend.deployment"]
