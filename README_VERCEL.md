# 犬博士 - Vercel 部署指南

## 项目结构 (Vercel 部署版)

```
dog-doctor/
├── api/
│   ├── index.py          # Vercel Python 入口
│   └── requirements.txt  # 轻量级依赖 (不含 PyTorch)
├── public/
│   └── index.html       # 前端 (静态文件)
├── backend/
│   ├── main.py         # FastAPI 后端 (支持 ONNX/PyTorch/模拟)
│   └── ml/
│       ├── inference_onnx.py  # ONNX Runtime 推理 (Vercel 用)
│       └── models/
│           └── best_model.onnx  # ONNX 模型 (~100MB)
├── vercel.json         # Vercel 配置
└── .vercelignore      # 部署忽略文件
```

## 部署步骤

### 1. 安装 Vercel CLI

```bash
npm install -g vercel
```

### 2. 登录 Vercel

```bash
vercel login
```

### 3. 部署

```bash
# 预览部署 (测试)
vercel

# 生产部署
vercel --prod
```

### 4. 配置环境变量 (可选)

在 Vercel 控制台设置：
- `PYTHON_VERSION`: `3.13` (默认)
- `DISABLE_ML`: `false` (启用 ML 推理)

## 推理模式说明

项目支持三种推理模式，**自动检测可用依赖**：

| 模式 | 依赖 | 体积 | 适用场景 |
|------|------|------|----------|
| ONNX Runtime | `onnxruntime` | ~30MB | **Vercel 部署 (推荐)** |
| PyTorch | `torch` + `torchvision` | ~800MB | 本地/有 GPU 环境 |
| 模拟模式 | 无 | 0 | 开发/测试 |

**优先级**: ONNX > PyTorch > 模拟

### Vercel 部署 (ONNX 模式)

1. `api/requirements.txt` 包含 `onnxruntime` (不含 PyTorch)
2. 模型文件: `backend/ml/models/best_model.onnx` (已导出)
3. 自动使用 ONNX Runtime 推理

### 本地开发 (PyTorch 模式)

1. 安装完整依赖: `pip install -r requirements.txt`
2. 模型文件: `backend/ml/models/best_model.pth`
3. 自动使用 PyTorch 推理

## 导出 ONNX 模型 (如需重新导出)

```bash
cd dog-doctor
python -m backend.ml.export_onnx
```

生成的 `best_model.onnx` 会保存到 `backend/ml/models/`。

## 前端 API 路径

前端使用**相对路径** (`API_BASE = ''`), 自动适配:
- 本地开发: `http://localhost:8000/api/...`
- Vercel 部署: `https://your-app.vercel.app/api/...`

无需手动修改。

## 常见问题

### Q: Vercel 部署失败, 提示 "Function size limit exceeded"

**A**: 检查 `.vercelignore` 是否正确排除:
- PyTorch 模型 (`best_model.pth`)
- 训练脚本 (`train.py`, `dataset.py` 等)
- 图表和日志文件

确保只部署:
- `api/` (代码 + 轻量依赖)
- `public/` (前端)
- `backend/ml/models/best_model.onnx` (~100MB)

### Q: 部署后识别结果是随机的 (模拟模式)

**A**: 检查:
1. `best_model.onnx` 文件是否存在
2. `api/requirements.txt` 是否包含 `onnxruntime`
3. 查看 Vercel 函数日志: `vercel logs`

### Q: 如何禁用 ML 推理 (仅用模拟模式)?

**A**: 设置环境变量 `DISABLE_ML=true`

## 技术细节

### ONNX Runtime vs PyTorch

| 特性 | ONNX Runtime | PyTorch |
|------|---------------|---------|
| 安装体积 | ~30MB | ~800MB |
| 推理速度 | 快 | 中等 |
| Vercel 兼容 | ✅ | ❌ (超出限制) |
| GPU 支持 | 有限 | 完整 |

### 模型转换

PyTorch → ONNX:
```python
torch.onnx.export(model, dummy_input, "best_model.onnx", ...)
```

ONNX Runtime 推理:
```python
session = ort.InferenceSession("best_model.onnx")
outputs = session.run(None, {"input": input_np})
```

## 项目链接

- GitHub: [你的仓库地址]
- Vercel: [你的 Vercel 项目地址]
- 演示: [你的 Vercel 域名]
