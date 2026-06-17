# ==========================================
# 犬博士 - HuggingFace Spaces Docker 镜像
# ==========================================
FROM python:3.10-slim

WORKDIR /app

# 系统依赖 (OpenCV/Pillow 需要)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# 先装 PyTorch CPU 版本 (只装一次, 大幅减小镜像体积)
RUN pip install --no-cache-dir \
    torch torchvision \
    --index-url https://download.pytorch.org/whl/cpu

# 安装其他 Python 依赖
COPY requirements_cloud.txt .
RUN pip install --no-cache-dir -r requirements_cloud.txt

# 复制应用代码
COPY backend/ ./backend/
COPY web/ ./web/

# HuggingFace Spaces 标准端口
EXPOSE 7860

ENV PYTHONUNBUFFERED=1

# 启动 FastAPI 服务
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "7860"]
