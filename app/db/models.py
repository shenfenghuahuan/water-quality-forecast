"""
数据库模型定义
定义 Sites 和 WaterData 两张表
"""
from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from datetime import datetime

from app.db.base import Base


class Site(Base):
    """
    监测站点表
    """
    __tablename__ = 'sites'
    
    site_name = Column(String(100), primary_key=True, comment='站点名称')
    province = Column(String(50), nullable=False, index=True, comment='省份')
    river_basin = Column(String(100), nullable=True, comment='流域')
    latitude = Column(Float, nullable=False, comment='纬度')
    longitude = Column(Float, nullable=False, comment='经度')
    created_at = Column(DateTime, default=datetime.utcnow, comment='创建时间')
    
    # 关联水质数据
    water_data = relationship('WaterData', back_populates='site', lazy='dynamic')
    
    def __repr__(self):
        return f"<Site(name={self.site_name}, province={self.province})>"
    
    def to_dict(self):
        return {
            'site_name': self.site_name,
            'province': self.province,
            'river_basin': self.river_basin,
            'latitude': self.latitude,
            'longitude': self.longitude
        }


class WaterData(Base):
    """
    水质监测数据表
    """
    __tablename__ = 'water_data'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    site_name = Column(String(100), ForeignKey('sites.site_name'), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True, comment='监测时间')
    
    # 9大水质参数
    temperature = Column(Float, nullable=True, comment='温度 (°C)')
    ph = Column(Float, nullable=True, comment='pH值')
    dissolved_oxygen = Column(Float, nullable=True, comment='溶解氧 (mg/L)')
    conductivity = Column(Float, nullable=True, comment='电导率 (μS/cm)')
    turbidity = Column(Float, nullable=True, comment='浊度 (NTU)')
    permanganate_index = Column(Float, nullable=True, comment='高锰酸盐指数 (mg/L)')
    ammonia = Column(Float, nullable=True, comment='氨氮 (mg/L)')
    total_phosphorus = Column(Float, nullable=True, comment='总磷 (mg/L)')
    total_nitrogen = Column(Float, nullable=True, comment='总氮 (mg/L)')
    
    # 水质等级
    water_quality_class = Column(String(10), nullable=True, index=True, comment='水质类别')
    
    # 关联站点
    site = relationship('Site', back_populates='water_data')
    
    # 复合索引
    __table_args__ = (
        Index('idx_site_timestamp', 'site_name', 'timestamp'),
        Index('idx_timestamp_class', 'timestamp', 'water_quality_class'),
    )
    
    def __repr__(self):
        return f"<WaterData(site={self.site_name}, time={self.timestamp}, class={self.water_quality_class})>"
    
    def to_dict(self):
        return {
            'id': self.id,
            'site_name': self.site_name,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'temperature': self.temperature,
            'ph': self.ph,
            'dissolved_oxygen': self.dissolved_oxygen,
            'conductivity': self.conductivity,
            'turbidity': self.turbidity,
            'permanganate_index': self.permanganate_index,
            'ammonia': self.ammonia,
            'total_phosphorus': self.total_phosphorus,
            'total_nitrogen': self.total_nitrogen,
            'water_quality_class': self.water_quality_class
        }
    
    def get_features(self):
        """获取用于模型预测的特征字典"""
        return {
            'temperature': self.temperature or 0,
            'ph': self.ph or 0,
            'dissolved_oxygen': self.dissolved_oxygen or 0,
            'conductivity': self.conductivity or 0,
            'turbidity': self.turbidity or 0,
            'permanganate_index': self.permanganate_index or 0,
            'ammonia': self.ammonia or 0,
            'total_phosphorus': self.total_phosphorus or 0,
            'total_nitrogen': self.total_nitrogen or 0
        }
