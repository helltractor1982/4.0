"""
导出训练好的 PyTorch 模型为 ONNX 格式
用法: python -m backend.ml.export_onnx
"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))

import torch
import numpy as np
from pathlib import Path

# 导入模型架构
from backend.ml.model import build_model, ResNet50CBAMClassifier, EfficientNetCBAMClassifier


def export_to_onnx(
    model_path: str,
    onnx_path: str,
    input_size: int = 224,
    num_classes: int = 120,
    device: str = "cpu",
):
    """
    将 PyTorch 模型导出为 ONNX 格式

    参数:
        model_path: .pth 模型文件路径
        onnx_path: 输出的 .onnx 文件路径
        input_size: 输入图片尺寸
        num_classes: 输出类别数
        device: 设备 (cpu/cuda)
    """
    print(f"[ONNX Export] 加载模型: {model_path}")

    if not os.path.exists(model_path):
        print(f"[ERROR] 模型文件不存在: {model_path}")
        return False

    # 加载 checkpoint
    checkpoint = torch.load(model_path, map_location="cpu", weights_only=False)

    # 判断模型架构
    if isinstance(checkpoint, dict) and "model_state" in checkpoint:
        state_dict = checkpoint["model_state"]
        num_classes = checkpoint.get("num_classes", 120)
    else:
        state_dict = checkpoint
        num_classes = 120

    # 判断架构类型
    has_cbam = any("cbam" in k for k in state_dict.keys())
    has_features = any(k.startswith("features.") for k in state_dict.keys())

    if has_cbam and has_features:
        model = EfficientNetCBAMClassifier(num_classes=num_classes)
        print("[ONNX Export] 检测到 EfficientNet + CBAM 架构")
    elif has_cbam and not has_features:
        model = ResNet50CBAMClassifier(num_classes=num_classes)
        print("[ONNX Export] 检测到 ResNet50 + CBAM 架构")
    else:
        model = build_model(num_classes=num_classes, pretrained=False)
        print("[ONNX Export] 检测到标准 ResNet50 架构")

    model.load_state_dict(state_dict)
    model.eval()
    model.to(device)

    # 创建 dummy 输入
    dummy_input = torch.randn(1, 3, input_size, input_size, device=device)

    # 导出 ONNX
    print(f"[ONNX Export] 导出到: {onnx_path}")
    os.makedirs(os.path.dirname(onnx_path), exist_ok=True)

    torch.onnx.export(
        model,
        dummy_input,
        onnx_path,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes={
            "input": {0: "batch_size"},
            "output": {0: "batch_size"},
        },
        opset_version=17,
        do_constant_folding=True,
        verbose=True,
    )

    # 验证导出的 ONNX 模型
    try:
        import onnx
        onnx_model = onnx.load(onnx_path)
        onnx.checker.check_model(onnx_model)
        print(f"[ONNX Export] ✅ ONNX 模型验证通过!")

        # 打印模型信息
        import onnxruntime as ort
        sess = ort.InferenceSession(onnx_path)
        print(f"[ONNX Export] 输入: {[i.name for i in sess.get_inputs()]}")
        print(f"[ONNX Export] 输出: {[o.name for o in sess.get_outputs()]}")
        return True
    except ImportError:
        print(f"[ONNX Export] ⚠️ onnx 包未安装，跳过验证")
        return True
    except Exception as e:
        print(f"[ONNX Export] ❌ ONNX 验证失败: {e}")
        return False


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="导出犬博士模型为 ONNX 格式")
    parser.add_argument("--model", type=str, default=None, help="模型文件路径")
    parser.add_argument("--output", type=str, default=None, help="输出 ONNX 文件路径")
    parser.add_argument("--input_size", type=int, default=224, help="输入图片尺寸")
    args = parser.parse_args()

    # 默认路径
    base_dir = os.path.dirname(os.path.abspath(__file__))
    model_path = args.model or os.path.join(base_dir, "models", "best_model.pth")
    onnx_path = args.output or os.path.join(base_dir, "models", "best_model.onnx")

    success = export_to_onnx(model_path, onnx_path, args.input_size)
    sys.exit(0 if success else 1)
