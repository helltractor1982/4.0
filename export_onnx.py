"""
导出 ResNet50CBAMClassifier 为 ONNX 格式，并生成前端品种标签 JSON

用法: python export_onnx.py
输出:
  - web/model.onnx       ONNX 模型文件
  - web/breed_labels.json 品种标签（前端推理用）
"""

import json
import sys
from pathlib import Path

# 将 backend 加入 sys.path
BACKEND_DIR = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

import torch
from ml.model import ResNet50CBAMClassifier
from ml.breed_mapping import BREED_MAP, get_class_names

# ====== 配置 ======
MODEL_PATH = BACKEND_DIR / "ml" / "models" / "best_model.pth"
ONNX_OUTPUT = Path(__file__).resolve().parent / "web" / "model.onnx"
LABELS_OUTPUT = Path(__file__).resolve().parent / "web" / "breed_labels.json"
INPUT_SIZE = 224
NUM_CLASSES = 120


def load_checkpoint(path: str):
    """加载模型 checkpoint"""
    print(f"[*] 加载 checkpoint: {path}")
    checkpoint = torch.load(path, map_location="cpu", weights_only=False)
    if isinstance(checkpoint, dict) and "model_state" in checkpoint:
        state_dict = checkpoint["model_state"]
        print(f"    checkpoint 格式: dict with 'model_state'")
    elif isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
        state_dict = checkpoint["model_state_dict"]
        print(f"    checkpoint 格式: dict with 'model_state_dict'")
    else:
        state_dict = checkpoint
        print(f"    checkpoint 格式: raw state_dict")
    return state_dict


def export_onnx():
    """导出 ONNX 模型"""
    print("=" * 60)
    print("Step 1/3: 构建模型并加载权重")
    print("=" * 60)

    # 构建模型
    model = ResNet50CBAMClassifier(num_classes=NUM_CLASSES, dropout=0.5)
    model.eval()

    # 加载权重
    state_dict = load_checkpoint(str(MODEL_PATH))
    model.load_state_dict(state_dict, strict=False)
    print("    [OK] 模型权重加载完成")

    # 创建 dummy input
    dummy_input = torch.randn(1, 3, INPUT_SIZE, INPUT_SIZE)

    # 验证模型可以正常推理
    with torch.no_grad():
        output = model(dummy_input)
        print(f"    PyTorch 输出形状: {output.shape} (期望: [1, {NUM_CLASSES}])")
        assert output.shape == (1, NUM_CLASSES), f"输出形状不匹配!"

    # ====== 导出 ONNX ======
    print(f"\n{'='*60}")
    print("Step 2/3: 导出 ONNX")
    print("=" * 60)

    ONNX_OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    # 使用 TorchScript 路径 (dynamo=False) 确保权重嵌入
    torch.onnx.export(
        model,
        dummy_input,
        str(ONNX_OUTPUT),
        export_params=True,
        opset_version=14,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes={
            "input": {0: "batch_size"},
            "output": {0: "batch_size"},
        },
        dynamo=False,
    )
    print(f"    [OK] ONNX 模型已保存: {ONNX_OUTPUT}")

    # 验证 ONNX 模型
    import onnx
    onnx_model = onnx.load(str(ONNX_OUTPUT))
    onnx.checker.check_model(onnx_model)
    print("    [OK] ONNX 模型校验通过")

    # 验证 ONNX 推理结果
    import onnxruntime as ort
    ort_session = ort.InferenceSession(str(ONNX_OUTPUT), providers=["CPUExecutionProvider"])
    ort_inputs = {"input": dummy_input.numpy()}
    ort_output = ort_session.run(None, ort_inputs)[0]
    print(f"    ONNX 输出形状: {ort_output.shape}")

    # 对比 PyTorch 和 ONNX 输出
    diff = torch.abs(output - torch.from_numpy(ort_output)).max().item()
    print(f"    PyTorch vs ONNX 最大误差: {diff:.6f}")
    if diff < 1e-4:
        print("    [OK] 输出一致，导出成功!")
    else:
        print(f"    [WARN] 误差较大: {diff}")

    file_size_mb = ONNX_OUTPUT.stat().st_size / (1024 * 1024)
    print(f"    ONNX 文件大小: {file_size_mb:.1f} MB")


def generate_labels():
    """生成前端品种标签 JSON"""
    print(f"\n{'='*60}")
    print("Step 3/3: 生成品种标签 JSON")
    print("=" * 60)

    # 按 class_idx 排序的标签列表
    labels = []
    for breed in sorted(BREED_MAP, key=lambda b: b["class_idx"]):
        labels.append({
            "class_idx": breed["class_idx"],
            "breed_id": breed["breed_id"],
            "name_zh": breed["name_zh"],
            "name_en": breed["name_en"],
            "synset_id": breed["synset_id"],
        })

    data = {
        "num_classes": NUM_CLASSES,
        "labels": labels,
    }

    LABELS_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(LABELS_OUTPUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"    [OK] 品种标签已保存: {LABELS_OUTPUT}")
    print(f"    品种数量: {len(labels)}")


if __name__ == "__main__":
    print("犬博士 - PyTorch → ONNX 模型导出")
    print(f"模型: ResNet50 + CBAM (120类)")
    print(f"输入: [1, 3, 224, 224]")
    print(f"输出: [1, 120] logits")
    print()

    export_onnx()
    generate_labels()

    print(f"\n{'='*60}")
    print("导出完成!")
    print(f"  ONNX 模型:    {ONNX_OUTPUT}")
    print(f"  品种标签:     {LABELS_OUTPUT}")
    print(f"{'='*60}")
