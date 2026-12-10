"""
数据库 CRUD 操作
"""
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, desc, asc
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple

from app.db.models import Site, WaterData
from app.core.config import GOOD_QUALITY_CLASSES


# ==================== Site CRUD ====================

def get_all_sites(db: Session) -> List[Site]:
    """获取所有站点"""
    return db.query(Site).all()


def get_site_by_name(db: Session, site_name: str) -> Optional[Site]:
    """根据名称获取站点"""
    return db.query(Site).filter(Site.site_name == site_name).first()


def get_sites_by_province(db: Session, province: str, river_basin: Optional[str] = None) -> List[Site]:
    """根据省份获取站点"""
    query = db.query(Site).filter(Site.province == province)
    if river_basin:
        query = query.filter(Site.river_basin == river_basin)
    return query.all()


def get_provinces_by_river_basin(db: Session, river_basin: str) -> List[str]:
    """根据流域获取省份列表"""
    result = db.query(Site.province).distinct().filter(Site.river_basin == river_basin).order_by(Site.province).all()
    provinces = [r[0] for r in result if r[0]]
    return provinces


def get_all_provinces(db: Session) -> List[str]:
    """获取所有省份列表"""
    result = db.query(Site.province).distinct().order_by(Site.province).all()
    provinces = [r[0] for r in result if r[0]]
    if not provinces:
        # 数据库为空时返回默认省份列表
        provinces = ['北京市', '上海市', '江苏省', '浙江省', '广东省', '四川省', '山东省', '河南省', '湖北省', '湖南省']
    return provinces


def get_all_river_basins(db: Session) -> List[str]:
    """获取所有流域列表"""
    result = db.query(Site.river_basin).distinct().order_by(Site.river_basin).all()
    basins = [r[0] for r in result if r[0]]
    if not basins:
        # 数据库为空时返回默认流域列表
        basins = ['长江流域', '黄河流域', '珠江流域', '淮河流域', '海河流域', '辽河流域', '松花江流域', '太湖流域']
    return basins


def create_site(db: Session, site_data: Dict[str, Any]) -> Site:
    """创建站点"""
    site = Site(**site_data)
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


# ==================== WaterData CRUD ====================

def get_water_data_by_filters(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None,
    site_name: Optional[str] = None,
    river_basin: Optional[str] = None,
    limit: int = 1000,
    offset: int = 0
) -> List[WaterData]:
    """根据筛选条件获取水质数据"""
    query = db.query(WaterData).join(Site)
    
    if start_date:
        query = query.filter(WaterData.timestamp >= start_date)
    if end_date:
        query = query.filter(WaterData.timestamp <= end_date)
    if province:
        query = query.filter(Site.province == province)
    if site_name:
        query = query.filter(WaterData.site_name == site_name)
    if river_basin:
        query = query.filter(Site.river_basin == river_basin)
    
    return query.order_by(WaterData.timestamp).offset(offset).limit(limit).all()


def get_data_count_by_filters(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None,
    site_name: Optional[str] = None
) -> int:
    """获取筛选条件下的数据总数"""
    query = db.query(func.count(WaterData.id)).join(Site)
    
    if start_date:
        query = query.filter(WaterData.timestamp >= start_date)
    if end_date:
        query = query.filter(WaterData.timestamp <= end_date)
    if province:
        query = query.filter(Site.province == province)
    if site_name:
        query = query.filter(WaterData.site_name == site_name)
    
    return query.scalar()


def get_average_ammonia_by_filters(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None
) -> float:
    """获取筛选条件下的平均氨氮浓度"""
    query = db.query(func.avg(WaterData.ammonia)).join(Site)
    
    if start_date:
        query = query.filter(WaterData.timestamp >= start_date)
    if end_date:
        query = query.filter(WaterData.timestamp <= end_date)
    if province:
        query = query.filter(Site.province == province)
    
    result = query.scalar()
    return round(result, 4) if result else 0.0


def get_good_quality_rate(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None
) -> float:
    """获取水质优良率 (I-III类占比)"""
    # 总数
    total_query = db.query(func.count(WaterData.id)).join(Site)
    good_query = db.query(func.count(WaterData.id)).join(Site).filter(
        WaterData.water_quality_class.in_(GOOD_QUALITY_CLASSES)
    )
    
    if start_date:
        total_query = total_query.filter(WaterData.timestamp >= start_date)
        good_query = good_query.filter(WaterData.timestamp >= start_date)
    if end_date:
        total_query = total_query.filter(WaterData.timestamp <= end_date)
        good_query = good_query.filter(WaterData.timestamp <= end_date)
    if province:
        total_query = total_query.filter(Site.province == province)
        good_query = good_query.filter(Site.province == province)
    
    total = total_query.scalar()
    good = good_query.scalar()
    
    if total == 0:
        return 0.0
    return round(good / total * 100, 2)


def get_worst_site_by_ammonia(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None
) -> Tuple[str, float]:
    """获取氨氮均值最高的站点"""
    query = db.query(
        WaterData.site_name,
        func.avg(WaterData.ammonia).label('avg_ammonia')
    ).join(Site)
    
    if start_date:
        query = query.filter(WaterData.timestamp >= start_date)
    if end_date:
        query = query.filter(WaterData.timestamp <= end_date)
    if province:
        query = query.filter(Site.province == province)
    
    result = query.group_by(WaterData.site_name).order_by(
        desc('avg_ammonia')
    ).first()
    
    if result:
        return result[0], round(result[1], 4)
    return '', 0.0


def get_site_stats_for_map(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None
) -> List[Dict[str, Any]]:
    """获取地图展示所需的站点统计数据"""
    query = db.query(
        Site.site_name,
        Site.latitude,
        Site.longitude,
        Site.province,
        func.avg(WaterData.ammonia).label('avg_ammonia'),
        func.count(WaterData.id).label('data_count')
    ).join(WaterData)
    
    if start_date:
        query = query.filter(WaterData.timestamp >= start_date)
    if end_date:
        query = query.filter(WaterData.timestamp <= end_date)
    if province:
        query = query.filter(Site.province == province)
    
    results = query.group_by(
        Site.site_name, Site.latitude, Site.longitude, Site.province
    ).all()
    
    return [
        {
            'site_name': r[0],
            'latitude': r[1],
            'longitude': r[2],
            'province': r[3],
            'avg_ammonia': round(r[4], 4) if r[4] else 0,
            'data_count': r[5]
        }
        for r in results
    ]


def get_ammonia_trend_by_month(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None
) -> List[Dict[str, Any]]:
    """获取氨氮月均变化趋势"""
    query = db.query(
        func.date_format(WaterData.timestamp, '%Y-%m').label('month'),
        func.avg(WaterData.ammonia).label('avg_ammonia')
    ).join(Site)
    
    if start_date:
        query = query.filter(WaterData.timestamp >= start_date)
    if end_date:
        query = query.filter(WaterData.timestamp <= end_date)
    if province:
        query = query.filter(Site.province == province)
    
    results = query.group_by('month').order_by('month').all()
    
    return [
        {'month': r[0], 'avg_ammonia': round(r[1], 4) if r[1] else 0}
        for r in results
    ]


def get_ammonia_trend_by_year(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None
) -> List[Dict[str, Any]]:
    """获取氨氮年均变化趋势"""
    query = db.query(
        func.year(WaterData.timestamp).label('year'),
        func.avg(WaterData.ammonia).label('avg_ammonia')
    ).join(Site)
    
    if start_date:
        query = query.filter(WaterData.timestamp >= start_date)
    if end_date:
        query = query.filter(WaterData.timestamp <= end_date)
    if province:
        query = query.filter(Site.province == province)
    
    results = query.group_by('year').order_by('year').all()
    
    return [
        {'year': r[0], 'avg_ammonia': round(r[1], 4) if r[1] else 0}
        for r in results
    ]


def get_time_range(db: Session) -> Tuple[datetime, datetime]:
    """获取数据的时间范围"""
    min_time = db.query(func.min(WaterData.timestamp)).scalar()
    max_time = db.query(func.max(WaterData.timestamp)).scalar()
    
    # 数据库为空时返回默认时间范围
    if not min_time or not max_time:
        min_time = datetime(2021, 1, 1)
        max_time = datetime(2025, 12, 31)
    
    return min_time, max_time


def get_site_time_series(
    db: Session,
    site_name: str,
    start_time: datetime,
    end_time: datetime
) -> List[WaterData]:
    """获取指定站点的时间序列数据"""
    return db.query(WaterData).filter(
        and_(
            WaterData.site_name == site_name,
            WaterData.timestamp >= start_time,
            WaterData.timestamp <= end_time
        )
    ).order_by(WaterData.timestamp).all()


def get_high_ammonia_cases(
    db: Session,
    threshold: float = 1.0,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """获取氨氮超标的典型案例"""
    # 找到氨氮超标的时间段
    subquery = db.query(
        WaterData.site_name,
        WaterData.timestamp,
        WaterData.ammonia
    ).filter(
        WaterData.ammonia >= threshold
    ).order_by(desc(WaterData.ammonia)).limit(limit).subquery()
    
    results = db.query(subquery).all()
    
    return [
        {
            'site_name': r[0],
            'timestamp': r[1].isoformat() if r[1] else None,
            'ammonia': r[2]
        }
        for r in results
    ]


def get_stable_period_cases(
    db: Session,
    max_ammonia: float = 0.5,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """获取水质平稳期的典型案例"""
    results = db.query(
        WaterData.site_name,
        WaterData.timestamp,
        WaterData.ammonia
    ).filter(
        WaterData.ammonia <= max_ammonia
    ).order_by(WaterData.timestamp.desc()).limit(limit).all()
    
    return [
        {
            'site_name': r[0],
            'timestamp': r[1].isoformat() if r[1] else None,
            'ammonia': r[2]
        }
        for r in results
    ]


def create_water_data(db: Session, data: Dict[str, Any]) -> WaterData:
    """创建水质数据记录"""
    water_data = WaterData(**data)
    db.add(water_data)
    db.commit()
    db.refresh(water_data)
    return water_data


def get_quality_distribution(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    province: Optional[str] = None
) -> Dict[str, Any]:
    """获取水质等级分布统计（数据库层面聚合）"""
    query = db.query(
        WaterData.water_quality_class,
        func.count(WaterData.id).label('count')
    ).join(Site)
    
    if start_date:
        query = query.filter(WaterData.timestamp >= start_date)
    if end_date:
        query = query.filter(WaterData.timestamp <= end_date)
    if province:
        query = query.filter(Site.province == province)
    
    results = query.group_by(WaterData.water_quality_class).all()
    
    # 计算总数和百分比
    total = sum(r[1] for r in results)
    distribution = {}
    for cls, count in results:
        if cls:
            distribution[cls] = {
                'count': count,
                'percentage': round(count / total * 100, 2) if total > 0 else 0
            }
    
    # 获取参数平均值
    param_query = db.query(
        func.avg(WaterData.ammonia).label('ammonia'),
        func.avg(WaterData.ph).label('ph'),
        func.avg(WaterData.dissolved_oxygen).label('dissolved_oxygen'),
        func.avg(WaterData.total_phosphorus).label('total_phosphorus'),
        func.avg(WaterData.total_nitrogen).label('total_nitrogen'),
        func.avg(WaterData.permanganate_index).label('permanganate_index')
    ).join(Site)
    
    if start_date:
        param_query = param_query.filter(WaterData.timestamp >= start_date)
    if end_date:
        param_query = param_query.filter(WaterData.timestamp <= end_date)
    if province:
        param_query = param_query.filter(Site.province == province)
    
    param_result = param_query.first()
    
    parameters = {
        'ammonia': round(param_result.ammonia, 4) if param_result.ammonia else 0,
        'ph': round(param_result.ph, 2) if param_result.ph else 0,
        'dissolved_oxygen': round(param_result.dissolved_oxygen, 3) if param_result.dissolved_oxygen else 0,
        'total_phosphorus': round(param_result.total_phosphorus, 4) if param_result.total_phosphorus else 0,
        'total_nitrogen': round(param_result.total_nitrogen, 3) if param_result.total_nitrogen else 0,
        'permanganate_index': round(param_result.permanganate_index, 3) if param_result.permanganate_index else 0
    }
    
    return {
        'total': total,
        'distribution': distribution,
        'parameters': parameters,
        'time_range': {
            'start': start_date.strftime('%Y-%m-%d') if start_date else None,
            'end': end_date.strftime('%Y-%m-%d') if end_date else None
        },
        'filter': {
            'province': province
        }
    }


def get_total_phosphorus_warning_candidates(
    db: Session,
    threshold: float,
    margin_ratio: float = 0.3,
    min_history_points: int = 7,
    limit: int = 200,
    province: Optional[str] = None,
    river_basin: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    获取总磷预警候选案例（两趟SQL优化版）。
    
    核心优化：
    1. 第一趟：一次性找出所有满足数据量条件的站点
    2. 第二趟：用子查询一次查出这些站点的最新记录（非N+1）
    3. 第三趟：批量获取站点信息（一次查询）
    """
    proximity_min = threshold * (1 - margin_ratio)
    
    # 第1步：筛选有足够数据量的站点（带省份/流域筛选）
    site_counts_q = db.query(
        WaterData.site_name,
        Site.province,
        Site.river_basin,
        func.count(WaterData.id).label('cnt')
    ).join(Site, Site.site_name == WaterData.site_name)
    
    if province:
        site_counts_q = site_counts_q.filter(Site.province == province)
    if river_basin:
        site_counts_q = site_counts_q.filter(Site.river_basin == river_basin)
    
    site_counts_q = site_counts_q.group_by(WaterData.site_name, Site.province, Site.river_basin)\
                                  .having(func.count(WaterData.id) >= min_history_points)
    
    # 一次性拿到所有合格站点的元数据
    qualified_sites_meta = {}
    for row in site_counts_q.all():
        qualified_sites_meta[row.site_name] = {
            'province': row.province,
            'river_basin': row.river_basin,
            'data_count': row.cnt  # 直接使用聚合结果，省得再查
        }
    
    if not qualified_sites_meta:
        return []
    
    qualified_site_names = list(qualified_sites_meta.keys())
    
    # 第2步：批量获取这些站点的最新记录
    latest_time_subq = db.query(
        WaterData.site_name,
        func.max(WaterData.timestamp).label('max_time')
    ).filter(WaterData.site_name.in_(qualified_site_names))\
     .group_by(WaterData.site_name).subquery()
    
    query = db.query(
        WaterData.site_name,
        WaterData.timestamp,
        WaterData.total_phosphorus,
    ).join(
        latest_time_subq,
        (WaterData.site_name == latest_time_subq.c.site_name) &
        (WaterData.timestamp == latest_time_subq.c.max_time)
    ).filter(
        WaterData.total_phosphorus.isnot(None),
        WaterData.total_phosphorus >= proximity_min,
        WaterData.total_phosphorus < threshold
    )
    
    latest_records = query.all()
    
    # 第3步：构建结果（元数据已取到，无需再查）
    candidates = []
    for row in latest_records:
        tp_value = float(row.total_phosphorus)
        meta = qualified_sites_meta.get(row.site_name, {})
        
        candidates.append({
            'site_name': row.site_name,
            'timestamp': row.timestamp.isoformat() if row.timestamp else None,
            'total_phosphorus': tp_value,
            'threshold': threshold,
            'gap_to_threshold': round(threshold - tp_value, 4),
            'data_count': meta.get('data_count', 0),
            'province': meta.get('province'),
            'river_basin': meta.get('river_basin')
        })
    
    # 按距离警戒线排序（近的优先），相同距离按数据量降序
    candidates.sort(key=lambda x: (x['gap_to_threshold'], -x['data_count']))
    return candidates[:limit]


def bulk_create_water_data(db: Session, data_list: List[Dict[str, Any]]) -> int:
    """批量创建水质数据"""
    objects = [WaterData(**data) for data in data_list]
    db.bulk_save_objects(objects)
    db.commit()
    return len(objects)

