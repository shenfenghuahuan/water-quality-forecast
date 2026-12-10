"""
分析仪表盘 API 路由
提供历史数据分析相关的接口
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, List, Dict, Any

from app.core.database import get_db
from app.db import crud

router = APIRouter(prefix="/api/analysis", tags=["Analysis"])


@router.get("/provinces")
def get_provinces(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """获取所有省份列表"""
    provinces = crud.get_all_provinces(db)
    return {"success": True, "data": provinces}


@router.get("/river-basins")
def get_river_basins(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """获取所有流域列表"""
    basins = crud.get_all_river_basins(db)
    return {"success": True, "data": basins}


@router.get("/sites")
def get_sites(
    province: Optional[str] = None,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """获取站点列表"""
    if province:
        sites = crud.get_sites_by_province(db, province)
    else:
        sites = crud.get_all_sites(db)
    return {
        "success": True,
        "data": [site.to_dict() for site in sites]
    }


@router.get("/time-range")
def get_time_range(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """获取数据时间范围"""
    min_time, max_time = crud.get_time_range(db)
    return {
        "success": True,
        "data": {
            "min_date": min_time.strftime("%Y-%m-%d") if min_time else None,
            "max_date": max_time.strftime("%Y-%m-%d") if max_time else None
        }
    }


@router.get("/kpis")
def get_kpis(
    start_date: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD"),
    province: Optional[str] = Query(None, description="省份"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    获取关键指标 (KPIs)
    - 总样本量
    - 平均氨氮
    - 水质优良率
    - 超标最严重站点
    """
    # 解析日期
    start_dt = datetime.strptime(start_date, "%Y-%m-%d") if start_date else None
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") if end_date else None
    
    # 获取各项指标
    total_count = crud.get_data_count_by_filters(db, start_dt, end_dt, province)
    avg_ammonia = crud.get_average_ammonia_by_filters(db, start_dt, end_dt, province)
    good_rate = crud.get_good_quality_rate(db, start_dt, end_dt, province)
    worst_site, worst_ammonia = crud.get_worst_site_by_ammonia(db, start_dt, end_dt, province)
    
    return {
        "success": True,
        "data": {
            "total_samples": total_count,
            "avg_ammonia": avg_ammonia,
            "good_quality_rate": good_rate,
            "worst_site": {
                "name": worst_site,
                "avg_ammonia": worst_ammonia
            }
        }
    }


@router.get("/map-data")
def get_map_data(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    province: Optional[str] = Query(None),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """获取地图展示数据"""
    start_dt = datetime.strptime(start_date, "%Y-%m-%d") if start_date else None
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") if end_date else None
    
    sites_data = crud.get_site_stats_for_map(db, start_dt, end_dt, province)
    
    return {
        "success": True,
        "data": sites_data
    }


@router.get("/ammonia-trend")
def get_ammonia_trend(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    province: Optional[str] = Query(None),
    granularity: str = Query("month", description="粒度: month 或 year"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """获取氨氮变化趋势"""
    start_dt = datetime.strptime(start_date, "%Y-%m-%d") if start_date else None
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") if end_date else None
    
    if granularity == "year":
        trend_data = crud.get_ammonia_trend_by_year(db, start_dt, end_dt, province)
    else:
        trend_data = crud.get_ammonia_trend_by_month(db, start_dt, end_dt, province)
    
    return {
        "success": True,
        "data": trend_data
    }


@router.get("/quality-distribution")
def get_quality_distribution(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    province: Optional[str] = Query(None),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """获取水质等级分布统计（数据库聚合，高性能）"""
    start_dt = datetime.strptime(start_date, "%Y-%m-%d") if start_date else None
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") if end_date else None
    
    result = crud.get_quality_distribution(db, start_dt, end_dt, province)
    
    return {
        "success": True,
        "data": result
    }


@router.get("/water-data")
def get_water_data(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    province: Optional[str] = Query(None),
    site_name: Optional[str] = Query(None),
    limit: int = Query(100, le=1000),
    offset: int = Query(0),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """获取水质数据列表"""
    start_dt = datetime.strptime(start_date, "%Y-%m-%d") if start_date else None
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") if end_date else None
    
    data = crud.get_water_data_by_filters(
        db, start_dt, end_dt, province, site_name, 
        limit=limit, offset=offset
    )
    
    return {
        "success": True,
        "data": [d.to_dict() for d in data],
        "count": len(data)
    }
