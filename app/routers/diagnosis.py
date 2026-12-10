"""
智能诊断 API 路由
提供水质分类预测接口
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional

from app.core.models_loader import get_model_loader

router = APIRouter(prefix="/api/diagnosis", tags=["Diagnosis"])


class WaterQualityInput(BaseModel):
    """水质参数输入模型"""
    temperature: float = Field(..., description="温度 (°C)", ge=-5, le=50)
    ph: float = Field(..., description="pH值", ge=0, le=14)
    dissolved_oxygen: float = Field(..., description="溶解氧 (mg/L)", ge=0)
    conductivity: float = Field(..., description="电导率 (μS/cm)", ge=0)
    turbidity: float = Field(..., description="浊度 (NTU)", ge=0)
    permanganate_index: float = Field(..., description="高锰酸盐指数 (mg/L)", ge=0)
    ammonia: float = Field(..., description="氨氮 (mg/L)", ge=0)
    total_phosphorus: float = Field(..., description="总磷 (mg/L)", ge=0)
    total_nitrogen: float = Field(..., description="总氮 (mg/L)", ge=0)


class DiagnosisResponse(BaseModel):
    """诊断结果响应模型"""
    success: bool
    water_quality_class: Optional[str]
    confidence: Optional[float]
    probabilities: Dict[str, float]
    radar_data: Dict[str, Any]
    message: str


@router.post("/classify", response_model=DiagnosisResponse)
def classify_water_quality(input_data: WaterQualityInput) -> DiagnosisResponse:
    """
    水质分类诊断
    
    输入9个水质参数，返回:
    - 水质等级 (I-V类或劣V类)
    - 置信度
    - 各等级概率分布
    - 雷达图数据
    """
    model_loader = get_model_loader()
    
    # 构建特征字典
    features = {
        'temperature': input_data.temperature,
        'ph': input_data.ph,
        'dissolved_oxygen': input_data.dissolved_oxygen,
        'conductivity': input_data.conductivity,
        'turbidity': input_data.turbidity,
        'permanganate_index': input_data.permanganate_index,
        'ammonia': input_data.ammonia,
        'total_phosphorus': input_data.total_phosphorus,
        'total_nitrogen': input_data.total_nitrogen
    }
    
    # 调用模型预测
    result = model_loader.classify_water_quality(features)
    
    if 'error' in result and result['error']:
        return DiagnosisResponse(
            success=False,
            water_quality_class=None,
            confidence=None,
            probabilities={},
            radar_data={},
            message=f"预测失败: {result['error']}"
        )
    
    # 构建雷达图数据 (归一化到0-100)
    radar_data = {
        'indicators': [
            {'name': '温度', 'max': 40},
            {'name': 'pH', 'max': 14},
            {'name': '溶解氧', 'max': 15},
            {'name': '电导率', 'max': 2000},
            {'name': '浊度', 'max': 200},
            {'name': '高锰酸盐', 'max': 15},
            {'name': '氨氮', 'max': 3},
            {'name': '总磷', 'max': 0.5},
            {'name': '总氮', 'max': 3}
        ],
        'values': [
            input_data.temperature,
            input_data.ph,
            input_data.dissolved_oxygen,
            input_data.conductivity / 20,  # 缩放以适应显示
            input_data.turbidity,
            input_data.permanganate_index,
            input_data.ammonia,
            input_data.total_phosphorus * 10,  # 放大以便显示
            input_data.total_nitrogen
        ]
    }
    
    return DiagnosisResponse(
        success=True,
        water_quality_class=result.get('class'),
        confidence=result.get('confidence'),
        probabilities=result.get('probabilities', {}),
        radar_data=radar_data,
        message="诊断成功"
    )


@router.get("/model-status")
def get_model_status() -> Dict[str, Any]:
    """获取模型加载状态"""
    model_loader = get_model_loader()
    
    return {
        "success": True,
        "classification_model_loaded": model_loader.classification_model is not None,
        "regression_model_loaded": model_loader.regression_model is not None,
        "classification_features": model_loader.classification_features,
        "regression_features": model_loader.regression_features
    }
