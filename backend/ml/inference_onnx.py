"""
ONNX Runtime 推理模块: 替代 PyTorch，适用于 Vercel 部署
体积: ONNX Runtime (~30MB) vs PyTorch (~800MB)
"""

import time
import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional

from PIL import Image

from .preprocess import decode_base64_image, preprocess_for_inference
from .breed_mapping import CLASS_TO_BREED_ID, NUM_CLASSES, build_id_to_breedid_map
from .config import TOP_K, CONFIDENCE_THRESHOLD

logger = logging.getLogger(__name__)

# 尝试导入 ONNX Runtime
try:
    import onnxruntime as ort

    ONNX_AVAILABLE = True
except ImportError:
    ONNX_AVAILABLE = False
    logger.warning("ONNX Runtime 未安装，将无法进行真实推理")


class ONNXInferenceEngine:
    """
    ONNX Runtime 推理引擎（替代 PyTorch）
    用法:
        engine = ONNXInferenceEngine()
        engine.load_model()
        results = engine.predict(image_or_base64)
    """

    def __init__(self, model_path: str = None, device: str = "cpu"):
        base_dir = Path(__file__).parent
        self.model_path = Path(model_path) if model_path else base_dir / "models" / "best_model.onnx"
        self.device = device
        self.session: Optional[ort.InferenceSession] = None
        self._loaded = False
        self._class_names = None  # 类别名列表
        self._id_to_breedid = None  # class_idx -> breed_id 映射

    def load_model(self, force_reload: bool = False) -> bool:
        """加载 ONNX 模型"""
        if self._loaded and not force_reload:
            return True

        if not ONNX_AVAILABLE:
            logger.error("ONNX Runtime 未安装，请运行: pip install onnxruntime")
            return False

        if not self.model_path.exists():
            logger.error(f"ONNX 模型文件不存在: {self.model_path}")
            logger.info("请先运行: python -m backend.ml.export_onnx")
            return False

        try:
            # 选择执行提供程序 (CPU 或 GPU)
            providers = ["CPUExecutionProvider"]
            if self.device == "cuda" and ort.get_device() == "GPU":
                providers.insert(0, "CUDAExecutionProvider")

            self.session = ort.InferenceSession(str(self.model_path), providers=providers)
            self._loaded = True

            # 加载类别映射
            try:
                self._class_names = self._load_class_names()
                self._id_to_breedid = build_id_to_breedid_map()
            except Exception as e:
                logger.warning(f"加载类别映射失败: {e}")

            logger.info(f"ONNX 模型加载成功: {self.model_path}")
            logger.info(f"  输入: {[i.name for i in self.session.get_inputs()]}")
            logger.info(f"  输出: {[o.name for o in self.session.get_outputs()]}")
            return True
        except Exception as e:
            logger.exception(f"ONNX 模型加载失败: {e}")
            return False

    def _load_class_names(self) -> List[str]:
        """加载类别名称 (从 class_names.json 或 breed_mapping)"""
        # 优先从 class_names.json 加载
        class_names_path = self.model_path.parent / "class_names.json"
        if class_names_path.exists():
            import json
            with open(class_names_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict):
                    return list(data.values())
        # 降级为 breed_mapping
        from .breed_mapping import get_class_names
        return get_class_names()

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def predict(
            self,
            image_input,
            top_k: int = TOP_K,
            remove_bg: bool = False,
    ) -> Dict:
        """
        识别犬种

        参数:
            image_input: PIL.Image 或 base64 字符串
            top_k: 返回 Top-K 结果数

        返回:
            {"success": True, "results": [...], "inference_time_ms": float}
        """
        if not self._loaded:
            if not self.load_model():
                return {"success": False, "results": [], "error": "模型未加载"}

        t_start = time.time()

        try:
            # 1. 输入处理
            if isinstance(image_input, str):
                image = decode_base64_image(image_input)
            elif isinstance(image_input, Image.Image):
                image = image_input
            else:
                return {"success": False, "results": [], "error": f"不支持的输入类型: {type(image_input)}"}

            # 2. 预处理 (与 PyTorch 版本一致)
            tensor = preprocess_for_inference(image, remove_bg=remove_bg)

            # 3. ONNX 推理
            input_name = self.session.get_inputs()[0].name
            output_name = self.session.get_outputs()[0].name

            # 转为 numpy
            input_np = tensor.numpy()

            outputs = self.session.run([output_name], {input_name: input_np})
            probabilities = outputs[0][0]  # shape: (num_classes,)

            # 4. Top-K 后处理
            top_indices = np.argsort(probabilities)[::-1][:top_k]
            top_probs = probabilities[top_indices]

            results = []
            for cls_idx, conf in zip(top_indices, top_probs):
                conf = float(conf)
                if conf < CONFIDENCE_THRESHOLD:
                    break

                cls_idx = int(cls_idx)

                # 映射 class_idx -> breed_id
                if self._id_to_breedid:
                    breed_id = self._id_to_breedid.get(str(cls_idx))
                else:
                    breed_id = CLASS_TO_BREED_ID.get(cls_idx)

                if not breed_id:
                    continue

                # 获取品种名称
                from .breed_mapping import CLASS_TO_BREED
                breed_info = CLASS_TO_BREED.get(cls_idx, {})

                results.append({
                    "breed_id": breed_id,
                    "name_zh": breed_info.get("name_zh", ""),
                    "name_en": breed_info.get("name_en", ""),
                    "class_idx": cls_idx,
                    "confidence": round(conf, 4),
                })

            inference_time_ms = (time.time() - t_start) * 1000

            # 5. 补充品种详细信息
            results = self._enrich_results(results)

            return {
                "success": True,
                "results": results,
                "top_result": results[0] if results else None,
                "inference_time_ms": round(inference_time_ms, 1),
            }

        except Exception as e:
            logger.exception("ONNX 推理失败")
            return {"success": False, "results": [], "error": str(e)}

    def _enrich_results(self, results: List[Dict]) -> List[Dict]:
        """用 breeds_data.py 补充品种详细信息"""
        try:
            from .breed_mapping import find_data_breed_by_name_en

            for r in results:
                breed = find_data_breed_by_name_en(r.get("name_en", ""))
                if breed:
                    r.update({
                        "origin": breed.get("origin", ""),
                        "size": breed.get("size", ""),
                        "weight_range": breed.get("weight_range", ""),
                        "height_range": breed.get("height_range", ""),
                        "lifespan": breed.get("lifespan", ""),
                        "personality": breed.get("personality", []),
                        "coat_color": breed.get("coat_color", []),
                        "coat_length": breed.get("coat_length", ""),
                        "shedding": breed.get("shedding", ""),
                        "exercise_need": breed.get("exercise_need", ""),
                        "feeding_tips": breed.get("feeding_tips", ""),
                        "forbidden_foods": breed.get("forbidden_foods", []),
                        "common_diseases": breed.get("common_diseases", []),
                        "vaccine_schedule": breed.get("vaccine_schedule", ""),
                        "grooming": breed.get("grooming", ""),
                        "tags": breed.get("tags", []),
                        "description": breed.get("description", ""),
                    })
        except Exception as e:
            logger.warning(f"丰富品种信息失败: {e}")

        return results


# 全局单例
_onnx_engine = None


def get_onnx_engine(force_reload: bool = False) -> ONNXInferenceEngine:
    """获取全局 ONNX 推理引擎单例"""
    global _onnx_engine
    if _onnx_engine is None or force_reload:
        _onnx_engine = ONNXInferenceEngine()
        _onnx_engine.load_model()
    return _onnx_engine


# ====== FastAPI 集成接口 (供 main.py 调用) ======

def init_onnx_inference_engine(
        model_path: str,
        class_names: Optional[List[str]] = None,
        id_to_breedid: Optional[Dict[str, str]] = None,
) -> bool:
    """
    初始化 ONNX 推理引擎
    与 init_inference_engine 接口保持一致
    """
    global _onnx_engine
    try:
        _onnx_engine = ONNXInferenceEngine(model_path=model_path)
        success = _onnx_engine.load_model()
        if success:
            logger.info(f"ONNX 推理引擎初始化成功: {model_path}")
        else:
            logger.warning(f"ONNX 推理引擎初始化失败")
        return success
    except Exception as e:
        logger.error(f"ONNX 推理引擎初始化异常: {e}")
        return False


def identify_dog_breed_onnx(image_base64: str, top_k: int = 3) -> Dict:
    """使用 ONNX 推理识别犬种"""
    global _onnx_engine
    if _onnx_engine is None:
        _onnx_engine = ONNXInferenceEngine()
        if not _onnx_engine.load_model():
            return {"results": [], "inference_time_ms": 0, "error": "模型未加载"}

    raw = _onnx_engine.predict(image_base64, top_k=top_k)

    if not raw.get("success"):
        return {"results": [], "inference_time_ms": 0, "error": raw.get("error", "推理失败")}

    return {
        "results": raw.get("results", []),
        "inference_time_ms": raw.get("inference_time_ms", 0),
    }


def is_onnx_model_loaded() -> bool:
    """检查 ONNX 模型是否已加载"""
    global _onnx_engine
    return _onnx_engine is not None and _onnx_engine.is_loaded
