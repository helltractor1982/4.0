"""
Vercel 部署入口 (API 路由处理)
Vercel Python Runtime 会自动检测 FastAPI/Flask 应用

项目结构:
- backend/: 后端代码 (PyTorch 可选, ONNX Runtime 优先)
- public/: 前端静态文件
- api/index.py: 此文件 (Vercel 入口)
"""

import sys
import os

# 将项目根目录加入 sys.path, 以便导入 backend
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 导入后端 FastAPI 应用
# backend/main.py 已支持:
#   1. ML_ENABLED=False 时使用模拟识别
#   2. 可通过环境变量 DISABLE_ML=true 禁用 ML
from backend.main import app

# Vercel 需要导出的 ASGI 应用实例
# (Vercel Python Runtime 会自动检测名为 `app` 的 ASGI 应用)
__all__ = ["app"]
