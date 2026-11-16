# Web platform (FastAPI + FastHTML). Build and run:
#   docker build -t mpc-lqr-platform .
#   docker run -p 8000:8000 -v mpc_lqr_data:/data mpc-lqr-platform
# then open http://localhost:8000
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    MUJOCO_GL=osmesa \
    PYOPENGL_PLATFORM=osmesa \
    PLATFORM_VIEWER=0 \
    HOST=0.0.0.0 \
    PORT=8000 \
    PLATFORM_RESULTS_DIR=/data \
    PLATFORM_WORKERS=1

# off-screen OpenGL (software) for the videos of the experiments
RUN apt-get update && apt-get install -y --no-install-recommends libosmesa6 libgl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY requirements-web.txt .
RUN pip install --no-cache-dir -r requirements-web.txt

COPY models/ models/
COPY configs/ configs/
COPY src/ src/
COPY app/ app/

RUN mkdir -p /data
VOLUME /data
EXPOSE 8000
CMD ["python", "-m", "app"]
