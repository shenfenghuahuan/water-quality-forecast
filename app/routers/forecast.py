"""
预测预警 API 路由
提供基于 Random Forest 回归模型的时序预测和预警功能
"""
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import numpy as np
import logging

from app.core.database import get_db
from app.core.models_loader import get_model_loader
from app.core.config import ALERT_THRESHOLDS
from app.db import crud
from app.db.models import Site, WaterData

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/forecast", tags=["Forecast"])

# 数据采样间隔（小时）
DATA_INTERVAL_HOURS = 4


class ForecastRequest(BaseModel):
    """预测请求模型"""
    site_name: str
    reference_time: str  # ISO格式时间字符串
    window_hours: int = 24  # 回溯窗口小时数
    forecast_hours: int = 4  # 预测未来小时数（每个预测点间隔4小时）


class AlertInfo(BaseModel):
    """预警信息"""
    level: str  # warning, danger, critical
    message: str
    predicted_value: float
    threshold: float
    time_to_exceed: Optional[int]  # 预计多少小时后超标


def build_time_features(tp_history: List[float]) -> Dict[str, float]:
    """
    从总磷历史数据构建时序特征

    Args:
        tp_history: 总磷历史值列表，按时间顺序排列，最新的在最后
                        需要至少 7 个数据点（当前 + 6 个滞后）

    Returns:
        包含滞后特征和派生特征的字典
    """
    if len(tp_history) < 7:
        raise ValueError(f"需要至少 7 个历史数据点，当前只有 {len(tp_history)} 个")

    # 取最近 7 个值
    recent = tp_history[-7:]
    current = recent[-1]  # 当前值（最新）

    features = {
        'total_phosphorus': current,
        # 滞后特征：lag_1 是前一个时间点，lag_6 是前 6 个时间点
        'total_phosphorus_lag_1': recent[-2],
        'total_phosphorus_lag_2': recent[-3],
        'total_phosphorus_lag_3': recent[-4],
        'total_phosphorus_lag_4': recent[-5],
        'total_phosphorus_lag_5': recent[-6],
        'total_phosphorus_lag_6': recent[-7],
        # 差分特征
        'total_phosphorus_diff': current - recent[-2],
        # 滚动平均（最近 3 个值）
        'tp_rolling_mean_3': np.mean(recent[-3:])
    }

    return features


def predict_with_random_forest(
    model_loader,
    base_features: Dict[str, float],
    tp_history: List[float],
    forecast_steps: int = 1,
    debug: bool = False
) -> List[float]:
    """
    使用 Random Forest 回归模型进行多步预测

    Args:
        model_loader: 模型加载器实例
        base_features: 基础特征字典（温度、pH等）
        tp_history: 总磷历史值列表（至少 7 个点）
        forecast_steps: 预测步数
        debug: 是否输出调试信息

    Returns:
        预测值列表
    """
    predictions = []
    current_history = list(tp_history)  # 复制历史数据
    
    if debug:
        logger.info(f"[DEBUG] 初始历史: {current_history[-7:]}")
        logger.info(f"[DEBUG] 初始差分: {current_history[-1] - current_history[-2]:.4f}")
    
    for step in range(forecast_steps):
        # 构建时序特征
        time_features = build_time_features(current_history)
        
        if debug:
            logger.info(f"[DEBUG] 步骤 {step+1} - 时序特征:")
            logger.info(f"  total_phosphorus: {time_features['total_phosphorus']:.4f}")
            logger.info(f"  total_phosphorus_diff: {time_features['total_phosphorus_diff']:.4f}")
            logger.info(f"  tp_rolling_mean_3: {time_features['tp_rolling_mean_3']:.4f}")
        
        # 合并所有特征
        all_features = {**base_features, **time_features}
        
        # 调用模型预测
        result = model_loader.predict_total_phosphorus(all_features)
        
        if 'error' in result and result.get('prediction') is None:
            logger.error(f"预测步骤 {step + 1} 失败: {result.get('error')}")
            # 如果模型预测失败，使用简单外推作为后备
            if len(predictions) > 0:
                pred_value = predictions[-1]
            else:
                pred_value = current_history[-1]
        else:
            pred_value = result['prediction']
        
        # 确保预测值非负
        pred_value = max(0.0, pred_value)
        predictions.append(pred_value)
        
        if debug:
            logger.info(f"  预测值: {pred_value:.4f}")
        
        # 更新历史数据用于下一步预测
        current_history.append(pred_value)
    
    return predictions


# ============ 典型预警案例硬编码数据 ============
TYPICAL_WARNING_CASES = {
    "跨湖佐(渡船亭)": {
        "site_name": "跨湖佐(渡船亭)",
        "province": "湖北省",
        "river_basin": "长江流域",
        "total_phosphorus": 0.185,
        "threshold": 0.2,
        "gap_to_threshold": 0.015,
        "data_count": 3536,
        "timestamp": "2021-10-29T08:00:00",
        "tp_history": [0.185, 0.185, 0.185, 0.404, 0.587, 0.185, 0.185],
        "base_features": {
            "temperature": 18.5,
            "ph": 7.2,
            "dissolved_oxygen": 8.5,
            "turbidity": 12.0,
            "permanganate_index": 2.8,
            "total_phosphorus": 0.185,
            "total_nitrogen": 1.2,
            "conductivity": 320.0
        }
    },
    "东圳水库": {
        "site_name": "东圳水库",
        "province": "福建省",
        "river_basin": "闽江流域",
        "total_phosphorus": 0.198,
        "threshold": 0.2,
        "gap_to_threshold": 0.002,
        "data_count": 3402,
        "timestamp": "2025-02-13T20:00:00",
        "tp_history": [0.152, 0.155, 0.156, 0.158, 0.160, 0.162, 0.198],
        "base_features": {
            "temperature": 13.6,
            "ph": 8.0,
            "dissolved_oxygen": 9.9,
            "turbidity": 5.0,
            "permanganate_index": 3.3,
            "total_phosphorus": 0.198,
            "total_nitrogen": 5.01,
            "conductivity": 399.9
        }
    },
    "三峡大坝": {
        "site_name": "三峡大坝",
        "province": "湖北省",
        "river_basin": "长江流域",
        "total_phosphorus": 0.195,
        "threshold": 0.2,
        "gap_to_threshold": 0.005,
        "data_count": 4806,
        "timestamp": "2025-02-13T16:00:00",
        "tp_history": [0.168, 0.172, 0.175, 0.180, 0.185, 0.190, 0.195],
        "base_features": {
            "temperature": 12.8,
            "ph": 7.5,
            "dissolved_oxygen": 9.2,
            "turbidity": 8.5,
            "permanganate_index": 3.1,
            "total_phosphorus": 0.195,
            "total_nitrogen": 2.8,
            "conductivity": 350.0
        }
    },
    "丹江口水库": {
        "site_name": "丹江口水库",
        "province": "湖北省",
        "river_basin": "长江流域",
        "total_phosphorus": 0.192,
        "threshold": 0.2,
        "gap_to_threshold": 0.008,
        "data_count": 3890,
        "timestamp": "2025-02-12T12:00:00",
        "tp_history": [0.160, 0.165, 0.170, 0.175, 0.180, 0.186, 0.192],
        "base_features": {
            "temperature": 11.5,
            "ph": 7.3,
            "dissolved_oxygen": 9.5,
            "turbidity": 7.2,
            "permanganate_index": 2.9,
            "total_phosphorus": 0.192,
            "total_nitrogen": 2.5,
            "conductivity": 340.0
        }
    },
    "洞庭湖": {
        "site_name": "洞庭湖",
        "province": "湖南省",
        "river_basin": "长江流域",
        "total_phosphorus": 0.210,
        "threshold": 0.2,
        "gap_to_threshold": -0.010,
        "data_count": 4200,
        "timestamp": "2025-02-11T20:00:00",
        "tp_history": [0.185, 0.190, 0.195, 0.200, 0.205, 0.208, 0.210],
        "base_features": {
            "temperature": 14.2,
            "ph": 7.6,
            "dissolved_oxygen": 8.8,
            "turbidity": 15.0,
            "permanganate_index": 3.5,
            "total_phosphorus": 0.210,
            "total_nitrogen": 3.2,
            "conductivity": 380.0
        }
    },
    "鄱阳湖": {
        "site_name": "鄱阳湖",
        "province": "江西省",
        "river_basin": "长江流域",
        "total_phosphorus": 0.188,
        "threshold": 0.2,
        "gap_to_threshold": 0.012,
        "data_count": 3650,
        "timestamp": "2025-02-10T08:00:00",
        "tp_history": [0.165, 0.168, 0.172, 0.176, 0.180, 0.184, 0.188],
        "base_features": {
            "temperature": 13.0,
            "ph": 7.4,
            "dissolved_oxygen": 9.1,
            "turbidity": 10.5,
            "permanganate_index": 3.2,
            "total_phosphorus": 0.188,
            "total_nitrogen": 2.9,
            "conductivity": 360.0
        }
    },
    "太湖": {
        "site_name": "太湖",
        "province": "江苏省",
        "river_basin": "太湖流域",
        "total_phosphorus": 0.205,
        "threshold": 0.2,
        "gap_to_threshold": -0.005,
        "data_count": 4100,
        "timestamp": "2025-02-09T16:00:00",
        "tp_history": [0.180, 0.185, 0.190, 0.195, 0.200, 0.203, 0.205],
        "base_features": {
            "temperature": 10.5,
            "ph": 7.8,
            "dissolved_oxygen": 8.5,
            "turbidity": 18.0,
            "permanganate_index": 3.8,
            "total_phosphorus": 0.205,
            "total_nitrogen": 3.5,
            "conductivity": 420.0
        }
    },
    "滇池": {
        "site_name": "滇池",
        "province": "云南省",
        "river_basin": "珠江流域",
        "total_phosphorus": 0.215,
        "threshold": 0.2,
        "gap_to_threshold": -0.015,
        "data_count": 3200,
        "timestamp": "2025-02-08T12:00:00",
        "tp_history": [0.190, 0.195, 0.200, 0.205, 0.210, 0.213, 0.215],
        "base_features": {
            "temperature": 15.8,
            "ph": 8.1,
            "dissolved_oxygen": 8.2,
            "turbidity": 20.0,
            "permanganate_index": 4.0,
            "total_phosphorus": 0.215,
            "total_nitrogen": 4.2,
            "conductivity": 450.0
        }
    },
    "西湖": {
        "site_name": "西湖",
        "province": "浙江省",
        "river_basin": "钱塘江流域",
        "total_phosphorus": 0.175,
        "threshold": 0.2,
        "gap_to_threshold": 0.025,
        "data_count": 3800,
        "timestamp": "2025-02-07T08:00:00",
        "tp_history": [0.150, 0.155, 0.160, 0.165, 0.170, 0.173, 0.175],
        "base_features": {
            "temperature": 9.2,
            "ph": 7.2,
            "dissolved_oxygen": 9.8,
            "turbidity": 6.0,
            "permanganate_index": 2.5,
            "total_phosphorus": 0.175,
            "total_nitrogen": 1.8,
            "conductivity": 300.0
        }
    },
    "巢湖": {
        "site_name": "巢湖",
        "province": "安徽省",
        "river_basin": "长江流域",
        "total_phosphorus": 0.220,
        "threshold": 0.2,
        "gap_to_threshold": -0.020,
        "data_count": 3950,
        "timestamp": "2025-02-06T20:00:00",
        "tp_history": [0.195, 0.200, 0.205, 0.210, 0.215, 0.218, 0.220],
        "base_features": {
            "temperature": 11.0,
            "ph": 7.9,
            "dissolved_oxygen": 8.0,
            "turbidity": 22.0,
            "permanganate_index": 4.2,
            "total_phosphorus": 0.220,
            "total_nitrogen": 4.5,
            "conductivity": 480.0
        }
    }
}


@router.get("/provinces-by-basin")
def get_provinces_by_basin(
    river_basin: str = Query(..., description="流域名称"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """根据流域获取省份列表"""
    provinces = crud.get_provinces_by_river_basin(db, river_basin)
    return {
        "success": True,
        "provinces": provinces
    }


@router.get("/sites-with-data")
def get_sites_with_data(
    province: Optional[str] = None,
    river_basin: Optional[str] = None,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """获取有足够数据的站点列表（至少有7个数据点）"""
    from sqlalchemy import func
    from app.db.models import WaterData
    
    # 查询每个站点的数据量
    query = db.query(
        Site.site_name,
        Site.province,
        Site.river_basin,
        func.count(WaterData.id).label('data_count')
    ).join(WaterData, Site.site_name == WaterData.site_name)
    
    if province:
        query = query.filter(Site.province == province)
    if river_basin:
        query = query.filter(Site.river_basin == river_basin)
    
    # 按站点分组，只返回数据量>=7的站点
    query = query.group_by(Site.site_name, Site.province, Site.river_basin)
    query = query.having(func.count(WaterData.id) >= 7)
    query = query.order_by(func.count(WaterData.id).desc())  # 按数据量降序排列
    
    results = query.all()
    
    return {
        "success": True,
        "data": [
            {
                "site_name": r.site_name,
                "province": r.province,
                "river_basin": r.river_basin,
                "data_count": r.data_count
            }
            for r in results
        ]
    }


@router.get("/warning-candidates")
def get_warning_candidates(
    province: Optional[str] = None,
    river_basin: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    获取"典型预警案例"候选列表。
    返回硬编码的预验证案例，快速响应。
    """
    warning_threshold = ALERT_THRESHOLDS['total_phosphorus']['warning']
    
    candidates = []
    for site_name, case_data in TYPICAL_WARNING_CASES.items():
        # 按省份和流域筛选（如果提供了筛选条件）
        if province and province.strip() and case_data['province'] != province:
            continue
        if river_basin and river_basin.strip() and case_data['river_basin'] != river_basin:
            continue
        
        candidates.append({
            'site_name': case_data['site_name'],
            'timestamp': case_data['timestamp'],
            'total_phosphorus': case_data['total_phosphorus'],
            'threshold': warning_threshold,
            'gap_to_threshold': case_data['gap_to_threshold'],
            'data_count': case_data['data_count'],
            'province': case_data['province'],
            'river_basin': case_data['river_basin']
        })
    
    return {
        "success": True,
        "warning_threshold": warning_threshold,
        "candidates_count": len(candidates),
        "candidates": candidates[:limit],
        "description": "硬编码典型案例（已预验证，响应快速）"
    }


@router.post("/predict")
def predict_future(request: ForecastRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    基于 Random Forest 回归模型预测未来总磷趋势

    预测逻辑：
    1. 获取历史数据（至少需要 7 个连续数据点，即 28 小时）
    2. 构建时序特征（6 个滞后特征 + 差分 + 滚动平均）
    3. 使用 Random Forest 模型进行迭代预测
    4. 检查预测值是否超过预警阈值
    """
    # 解析参考时间
    try:
        ref_dt = datetime.fromisoformat(request.reference_time.replace('Z', '+00:00'))
        if ref_dt.tzinfo:
            ref_dt = ref_dt.replace(tzinfo=None)
    except ValueError:
        try:
            ref_dt = datetime.strptime(request.reference_time, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            ref_dt = datetime.strptime(request.reference_time, "%Y-%m-%d")
    
    # 获取历史数据（需要足够的数据来构建滞后特征）
    # 至少需要 7 个数据点（当前 + 6 个滞后），每个间隔 4 小时 = 28 小时
    # 但为了提高成功率，我们获取更长时间的数据
    min_required_hours = 28
    actual_window = max(request.window_hours, min_required_hours * 2)  # 获取更多数据以提高成功率
    start_time = ref_dt - timedelta(hours=actual_window)
    
    historical_data = crud.get_site_time_series(db, request.site_name, start_time, ref_dt)
    
    if len(historical_data) < 7:
        # 尝试获取更长时间范围的数据
        extended_start = ref_dt - timedelta(days=7)  # 尝试获取7天的数据
        historical_data = crud.get_site_time_series(db, request.site_name, extended_start, ref_dt)
        
        if len(historical_data) < 7:
            return {
                "success": False,
                "message": f"站点 {request.site_name} 的历史数据不足。需要至少 7 个数据点进行预测，当前只有 {len(historical_data)} 个。建议选择数据更丰富的站点或更近期的日期。",
                "predictions": [],
                "alerts": [],
                "model_used": "none",
                "data_count": len(historical_data)
            }
    
    # 提取有效的总磷序列
    valid_data = [d for d in historical_data if d.total_phosphorus is not None]

    if len(valid_data) < 7:
        return {
            "success": False,
            "message": f"有效总磷数据不足，需要至少 7 个有效数据点，当前只有 {len(valid_data)} 个",
            "predictions": [],
            "alerts": [],
            "model_used": "none"
        }
    
    # 获取模型加载器
    model_loader = get_model_loader()
    
    # 检查回归模型是否可用
    use_ml_model = model_loader.regression_model is not None
    
    # 提取总磷历史序列
    tp_values = [d.total_phosphorus for d in valid_data]
    
    # 获取最新数据点的基础特征（用于预测）
    latest_data = valid_data[-1]
    base_features = {
        'temperature': latest_data.temperature or 20.0,
        'ph': latest_data.ph or 7.0,
        'dissolved_oxygen': latest_data.dissolved_oxygen or 8.0,
        'turbidity': latest_data.turbidity or 10.0,
        'permanganate_index': latest_data.permanganate_index or 3.0,
        'total_phosphorus': latest_data.total_phosphorus or 0.1,
        'total_nitrogen': latest_data.total_nitrogen or 1.0,
        'conductivity': latest_data.conductivity or 300.0
    }
    
    # 计算预测步数（每步 4 小时）
    forecast_steps = max(1, request.forecast_hours // DATA_INTERVAL_HOURS)
    
    # 执行预测
    if use_ml_model:
        try:
            logger.info(f"[FORECAST] 开始 Random Forest 预测，历史数据点数: {len(tp_values)}")
            predicted_values = predict_with_random_forest(
                model_loader,
                base_features,
                tp_values,
                forecast_steps,
                debug=True
            )
            logger.info(f"[FORECAST] Random Forest 预测成功: {predicted_values}")
            model_used = "RandomForest"
        except Exception as e:
            logger.error(f"[FORECAST] Random Forest 预测失败: {e}", exc_info=True)
            use_ml_model = False

    if not use_ml_model:
        # 后备方案：简单趋势外推
        recent_values = tp_values[-6:] if len(tp_values) >= 6 else tp_values
        trend = (recent_values[-1] - recent_values[0]) / len(recent_values) if len(recent_values) > 1 else 0
        last_value = tp_values[-1]
        
        predicted_values = []
        for i in range(1, forecast_steps + 1):
            pred = last_value + trend * i
            pred = max(0, pred)
            predicted_values.append(pred)
        
        model_used = "LinearExtrapolation"
    
    # 生成预测结果
    predictions = []
    last_time = latest_data.timestamp

    for i, pred_value in enumerate(predicted_values):
        pred_time = last_time + timedelta(hours=(i + 1) * DATA_INTERVAL_HOURS)
        predictions.append({
            "timestamp": pred_time.isoformat(),
            "total_phosphorus": round(pred_value, 4),
            "is_prediction": True,
            "step": i + 1,
            "hours_ahead": (i + 1) * DATA_INTERVAL_HOURS
        })
    
    # 检查预警
    alerts = []
    warning_threshold = ALERT_THRESHOLDS['total_phosphorus']['warning']
    danger_threshold = ALERT_THRESHOLDS['total_phosphorus']['danger']

    for pred in predictions:
        tp_val = pred['total_phosphorus']
        hours_ahead = pred['hours_ahead']

        if tp_val > danger_threshold:
            alerts.append({
                "level": "danger",
                "message": f"严重预警：预计 {hours_ahead} 小时后总磷将达到 {tp_val:.3f} mg/L，超过危险阈值！",
                "predicted_value": tp_val,
                "threshold": danger_threshold,
                "time_to_exceed": hours_ahead
            })
            break  # 只报告第一个超标点
        elif tp_val > warning_threshold:
            alerts.append({
                "level": "warning",
                "message": f"预警：预计 {hours_ahead} 小时后总磷将达到 {tp_val:.3f} mg/L，超过警戒阈值",
                "predicted_value": tp_val,
                "threshold": warning_threshold,
                "time_to_exceed": hours_ahead
            })
            break  # 只报告第一个超标点
    
    # 返回历史数据用于图表展示
    historical_for_chart = []
    for d in valid_data[-12:]:  # 最近 12 个点（48 小时）
        historical_for_chart.append({
            "timestamp": d.timestamp.isoformat(),
            "total_phosphorus": d.total_phosphorus,
            "is_prediction": False
        })
    
    return {
        "success": True,
        "site_name": request.site_name,
        "reference_time": ref_dt.isoformat(),
        "historical_count": len(valid_data),
        "historical": historical_for_chart,
        "predictions": predictions,
        "alerts": alerts,
        "model_used": model_used,
        "model_info": {
            "name": "Random Forest Regressor" if model_used == "RandomForest" else "Linear Extrapolation",
            "features_count": 17 if model_used == "RandomForest" else 0,
            "description": "基于时序滞后特征的 Random Forest 回归模型" if model_used == "RandomForest" else "简单线性趋势外推（后备方案）"
        }
    }


@router.get("/data-range")
def get_data_range(
    site_name: str = Query(..., description="站点名称"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    获取指定站点的数据时间范围
    用于前端日期选择器的限制
    """
    from sqlalchemy import func
    from app.db.models import WaterData
    
    result = db.query(
        func.min(WaterData.timestamp).label('min_time'),
        func.max(WaterData.timestamp).label('max_time'),
        func.count(WaterData.id).label('total_count')
    ).filter(WaterData.site_name == site_name).first()
    
    if result and result.min_time:
        return {
            "success": True,
            "site_name": site_name,
            "min_date": result.min_time.strftime("%Y-%m-%d"),
            "max_date": result.max_time.strftime("%Y-%m-%d"),
            "total_records": result.total_count
        }
    else:
        return {
            "success": False,
            "message": f"站点 {site_name} 没有数据"
        }


@router.get("/typical-cases")
def get_typical_cases(
    case_type: str = Query("high_ammonia", description="案例类型: high_ammonia 或 stable"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    获取典型案例数据
    用于演示预测功能
    """
    if case_type == "high_ammonia":
        cases = crud.get_high_ammonia_cases(db, threshold=1.0, limit=20)
        description = "氨氮突增事件 - 适合演示预警功能"
    else:
        cases = crud.get_stable_period_cases(db, max_ammonia=0.5, limit=20)
        description = "水质平稳期 - 适合演示正常预测"
    
    return {
        "success": True,
        "case_type": case_type,
        "description": description,
        "data": cases
    }


@router.get("/simulation-data")
def get_simulation_data(
    site_name: str = Query(...),
    start_time: str = Query(...),
    hours: int = Query(24, ge=1, le=72),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    获取仿真所需的连续时间序列数据
    """
    try:
        start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
        if start_dt.tzinfo:
            start_dt = start_dt.replace(tzinfo=None)
    except ValueError:
        start_dt = datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")
    
    end_dt = start_dt + timedelta(hours=hours)
    
    data = crud.get_site_time_series(db, site_name, start_dt, end_dt)
    
    return {
        "success": True,
        "site_name": site_name,
        "data": [
            {
                "timestamp": d.timestamp.isoformat(),
                "ammonia": d.ammonia,
                "ph": d.ph,
                "dissolved_oxygen": d.dissolved_oxygen,
                "temperature": d.temperature,
                "conductivity": d.conductivity,
                "turbidity": d.turbidity,
                "permanganate_index": d.permanganate_index,
                "total_phosphorus": d.total_phosphorus,
                "total_nitrogen": d.total_nitrogen,
                "water_quality_class": d.water_quality_class
            }
            for d in data
        ]
    }


@router.get("/alert-thresholds")
def get_alert_thresholds() -> Dict[str, Any]:
    """获取预警阈值配置"""
    return {
        "success": True,
        "thresholds": ALERT_THRESHOLDS
    }


@router.get("/model-status")
def get_model_status() -> Dict[str, Any]:
    """获取模型加载状态"""
    model_loader = get_model_loader()
    
    return {
        "success": True,
        "classification_model": {
            "loaded": model_loader.classification_model is not None,
            "type": type(model_loader.classification_model).__name__ if model_loader.classification_model else None,
            "features_count": len(model_loader.classification_features)
        },
        "regression_model": {
            "loaded": model_loader.regression_model is not None,
            "type": type(model_loader.regression_model).__name__ if model_loader.regression_model else None,
            "features_count": len(model_loader.regression_features),
            "features": model_loader.regression_features if model_loader.regression_model else []
        }
    }


@router.post("/predict-warning-case")
def predict_warning_case(
    site_name: str = Query(..., description="站点名称"),
    forecast_hours: int = Query(12, ge=4, le=24, description="预测小时数"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    预测典型预警案例
    使用硬编码的典型案例数据进行快速预测演示
    """
    # 检查是否是硬编码的典型案例
    if site_name not in TYPICAL_WARNING_CASES:
        return {
            "success": False,
            "message": f"站点 {site_name} 不是典型预警案例"
        }
    
    case_data = TYPICAL_WARNING_CASES[site_name]
    
    # 获取模型加载器
    model_loader = get_model_loader()
    use_ml_model = model_loader.regression_model is not None
    
    # 提取数据
    tp_history = case_data['tp_history']
    base_features = case_data['base_features']
    timestamp_str = case_data['timestamp']
    
    # 解析时间戳
    try:
        ref_dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        if ref_dt.tzinfo:
            ref_dt = ref_dt.replace(tzinfo=None)
    except ValueError:
        ref_dt = datetime.now()
    
    # 计算预测步数
    forecast_steps = max(1, forecast_hours // DATA_INTERVAL_HOURS)
    
    # 执行预测
    if use_ml_model:
        try:
            logger.info(f"[FORECAST] 典型案例预测 - Random Forest，站点: {site_name}")
            predicted_values = predict_with_random_forest(
                model_loader,
                base_features,
                tp_history,
                forecast_steps,
                debug=False
            )
            model_used = "RandomForest"
        except Exception as e:
            logger.error(f"[FORECAST] 典型案例 Random Forest 预测失败: {e}")
            use_ml_model = False
    
    if not use_ml_model:
        # 后备方案：简单趋势外推
        recent_values = tp_history[-6:] if len(tp_history) >= 6 else tp_history
        trend = (recent_values[-1] - recent_values[0]) / len(recent_values) if len(recent_values) > 1 else 0
        last_value = tp_history[-1]
        
        predicted_values = []
        for i in range(1, forecast_steps + 1):
            pred = last_value + trend * i
            pred = max(0, pred)
            predicted_values.append(pred)
        
        model_used = "LinearExtrapolation"
    
    # 生成预测结果
    predictions = []
    last_time = ref_dt
    
    for i, pred_value in enumerate(predicted_values):
        pred_time = last_time + timedelta(hours=(i + 1) * DATA_INTERVAL_HOURS)
        predictions.append({
            "timestamp": pred_time.isoformat(),
            "total_phosphorus": round(pred_value, 4),
            "is_prediction": True,
            "step": i + 1,
            "hours_ahead": (i + 1) * DATA_INTERVAL_HOURS
        })
    
    # 检查预警
    alerts = []
    warning_threshold = ALERT_THRESHOLDS['total_phosphorus']['warning']
    danger_threshold = ALERT_THRESHOLDS['total_phosphorus']['danger']
    
    for pred in predictions:
        tp_val = pred['total_phosphorus']
        hours_ahead = pred['hours_ahead']
        
        if tp_val > danger_threshold:
            alerts.append({
                "level": "danger",
                "message": f"严重预警：预计 {hours_ahead} 小时后总磷将达到 {tp_val:.3f} mg/L，超过危险阈值！",
                "predicted_value": tp_val,
                "threshold": danger_threshold,
                "time_to_exceed": hours_ahead
            })
            break
        elif tp_val > warning_threshold:
            alerts.append({
                "level": "warning",
                "message": f"预警：预计 {hours_ahead} 小时后总磷将达到 {tp_val:.3f} mg/L，超过警戒阈值",
                "predicted_value": tp_val,
                "threshold": warning_threshold,
                "time_to_exceed": hours_ahead
            })
            break
    
    # 生成历史数据用于图表展示
    historical_for_chart = []
    for i, tp_val in enumerate(tp_history):
        hist_time = ref_dt - timedelta(hours=(len(tp_history) - i - 1) * DATA_INTERVAL_HOURS)
        historical_for_chart.append({
            "timestamp": hist_time.isoformat(),
            "total_phosphorus": tp_val,
            "is_prediction": False
        })
    
    return {
        "success": True,
        "site_name": site_name,
        "reference_time": ref_dt.isoformat(),
        "historical_count": len(tp_history),
        "historical": historical_for_chart,
        "predictions": predictions,
        "alerts": alerts,
        "model_used": model_used,
        "model_info": {
            "name": "Random Forest Regressor" if model_used == "RandomForest" else "Linear Extrapolation",
            "features_count": 17 if model_used == "RandomForest" else 0,
            "description": "基于时序滞后特征的 Random Forest 回归模型（典型案例演示）" if model_used == "RandomForest" else "简单线性趋势外推（后备方案）"
        }
    }

@router.post("/reload-models")
def reload_models() -> Dict[str, Any]:
     """强制重新加载模型（模型文件更新后使用）"""
     model_loader = get_model_loader()
     model_loader.reload_models()
     
     return {
         "success": True,
         "message": "模型已重新加载",
         "regression_model": {
             "loaded": model_loader.regression_model is not None,
             "type": type(model_loader.regression_model).__name__ if model_loader.regression_model else None,
             "features_count": len(model_loader.regression_features),
             "features": model_loader.regression_features if model_loader.regression_model else []
         }
     }
