import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
import logging
import time
import os
import re

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('import_to_mysql.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 数据库配置（优先读环境变量）
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', '3306')),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', '123456'),
    'database': os.getenv('DB_NAME', 'water_quality_db')
}

# CSV文件路径（使用绝对路径）
CSV_FILE = os.path.join(os.path.dirname(__file__), 'Water_Quality_2021_2025_Cleaned.csv')

# 表名
SITES_TABLE = 'sites'
WATER_RECORDS_TABLE = 'water_data'

# 分块大小
CHUNKSIZE = 100000

def create_db_engine():
    """创建数据库引擎"""
    connection_string = f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset=utf8mb4"
    engine = create_engine(
        connection_string,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        pool_recycle=3600
    )
    return engine

def create_table(engine):
    """创建数据库表"""
    with engine.connect() as conn:
        # 开始事务
        trans = conn.begin()
        try:
            # 先删除现有表（如果存在），确保数据导入的完整性
            # 先删除water_data表（因为它依赖于sites表）
            drop_water_data_sql = f"DROP TABLE IF EXISTS {WATER_RECORDS_TABLE}"
            conn.execute(text(drop_water_data_sql))
            logger.info(f"数据库表 {WATER_RECORDS_TABLE} 删除成功")
            
            # 删除sites表
            drop_sites_sql = f"DROP TABLE IF EXISTS {SITES_TABLE}"
            conn.execute(text(drop_sites_sql))
            logger.info(f"数据库表 {SITES_TABLE} 删除成功")
            
            # 创建sites表 - 匹配Site模型
            create_sites_sql = f"""
            CREATE TABLE {SITES_TABLE} (
                site_name VARCHAR(100) PRIMARY KEY COMMENT '站点名称',
                province VARCHAR(50) NOT NULL COMMENT '省份',
                river_basin VARCHAR(100) COMMENT '流域',
                latitude DOUBLE NOT NULL COMMENT '纬度',
                longitude DOUBLE NOT NULL COMMENT '经度',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                INDEX idx_province (province)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='监测站点表';
            """
            conn.execute(text(create_sites_sql))
            logger.info(f"数据库表 {SITES_TABLE} 创建成功")
            
            # 创建water_data表 - 匹配WaterData模型
            create_water_data_sql = f"""
            CREATE TABLE {WATER_RECORDS_TABLE} (
                id INT AUTO_INCREMENT PRIMARY KEY COMMENT '记录ID',
                site_name VARCHAR(100) NOT NULL COMMENT '关联站点',
                timestamp DATETIME NOT NULL COMMENT '监测时间',
                temperature DOUBLE COMMENT '温度 (°C)',
                ph DOUBLE COMMENT 'pH值',
                dissolved_oxygen DOUBLE COMMENT '溶解氧 (mg/L)',
                conductivity DOUBLE COMMENT '电导率 (μS/cm)',
                turbidity DOUBLE COMMENT '浊度 (NTU)',
                permanganate_index DOUBLE COMMENT '高锰酸盐指数 (mg/L)',
                ammonia DOUBLE COMMENT '氨氮 (mg/L)',
                total_phosphorus DOUBLE COMMENT '总磷 (mg/L)',
                total_nitrogen DOUBLE COMMENT '总氮 (mg/L)',
                water_quality_class VARCHAR(10) COMMENT '水质类别',
                INDEX idx_site_timestamp (site_name, timestamp),
                INDEX idx_water_quality_class (water_quality_class),
                FOREIGN KEY (site_name) REFERENCES {SITES_TABLE}(site_name) ON DELETE CASCADE ON UPDATE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='水质监测数据表';
            """
            conn.execute(text(create_water_data_sql))
            logger.info(f"数据库表 {WATER_RECORDS_TABLE} 创建成功")
            
            # 提交事务
            trans.commit()
        except Exception as e:
            # 回滚事务
            trans.rollback()
            logger.error(f"创建表失败：{str(e)}")
            raise

def import_data():
    """导入数据到MySQL数据库"""
    # 创建数据库引擎
    engine = create_db_engine()
    
    total_rows = 0
    start_time = time.time()
    
    try:
        # 创建数据库表（会先删除现有表）
        create_table(engine)
        
        logger.info(f"开始处理CSV文件：{CSV_FILE}")
        
        # 1. 先处理站点数据 - 使用分块方式提取唯一站点
        logger.info("\n[1/3] 提取并导入站点数据...")
        
        # 收集所有唯一站点
        unique_sites = set()
        sites_dict = {}
        
        # 第一次分块读取 - 仅收集站点信息
        logger.info("正在扫描文件以收集站点信息...")
        chunk_iter = pd.read_csv(CSV_FILE, chunksize=CHUNKSIZE)
        
        for chunk in chunk_iter:
            # 标准化站点名称
            chunk['site_name'] = chunk['site_name'].astype(str).str.strip()
            chunk['site_name'] = chunk['site_name'].str.replace(r'\s+', '', regex=True, flags=re.IGNORECASE)
            chunk['site_name'] = chunk['site_name'].str.replace(r'（', '(', regex=True)
            chunk['site_name'] = chunk['site_name'].str.replace(r'）', ')', regex=True)
            chunk['site_name'] = chunk['site_name'].str.strip()
            
            # 提取站点信息
            site_columns = ['site_name', 'province', 'river_basin', 'latitude', 'longitude']
            sites_in_chunk = chunk[site_columns].drop_duplicates(subset=['site_name'])
            
            for _, row in sites_in_chunk.iterrows():
                site_name = row['site_name']
                # 验证必填字段
                if (pd.notna(row['province']) and 
                    pd.notna(row['latitude']) and 
                    pd.notna(row['longitude']) and 
                    site_name not in unique_sites):
                    unique_sites.add(site_name)
                    sites_dict[site_name] = {
                        'site_name': site_name,
                        'province': row['province'],
                        'river_basin': row['river_basin'],
                        'latitude': row['latitude'],
                        'longitude': row['longitude']
                    }
        
        logger.info(f"共提取到 {len(unique_sites)} 个唯一站点")
        
        # 插入站点数据
        insert_sites_sql = text(f"""
            INSERT INTO {SITES_TABLE} (site_name, province, river_basin, latitude, longitude)
            VALUES (:site_name, :province, :river_basin, :latitude, :longitude)
            ON DUPLICATE KEY UPDATE 
                province = VALUES(province),
                river_basin = VALUES(river_basin),
                latitude = VALUES(latitude),
                longitude = VALUES(longitude)
        """)
        
        # 转换站点数据并清理NaN值
        sites_data = list(sites_dict.values())
        for item in sites_data:
            for key, value in item.items():
                if pd.isna(value):
                    item[key] = None
        
        # 分块插入站点数据（如果站点数量很大）
        site_chunk_size = 1000
        for i in range(0, len(sites_data), site_chunk_size):
            site_chunk = sites_data[i:i+site_chunk_size]
            with engine.begin() as conn:
                conn.execute(insert_sites_sql, site_chunk)
            logger.info(f"完成站点块 {i//site_chunk_size + 1}/{(len(sites_data)//site_chunk_size) + 1} 导入")
        
        logger.info(f"站点数据导入完成")
        
        # 2. 导入水质数据 - 分块处理
        logger.info("\n[2/3] 导入水质数据...")
        
        # 准备插入SQL
        insert_water_sql = text(f"""
            INSERT INTO {WATER_RECORDS_TABLE} (site_name, timestamp, temperature, ph, dissolved_oxygen, 
                                            conductivity, turbidity, permanganate_index, ammonia, 
                                            total_phosphorus, total_nitrogen, water_quality_class)
            VALUES (:site_name, :timestamp, :temperature, :ph, :dissolved_oxygen, 
                    :conductivity, :turbidity, :permanganate_index, :ammonia, 
                    :total_phosphorus, :total_nitrogen, :water_quality_class)
            ON DUPLICATE KEY UPDATE 
                temperature = VALUES(temperature),
                ph = VALUES(ph),
                dissolved_oxygen = VALUES(dissolved_oxygen),
                conductivity = VALUES(conductivity),
                turbidity = VALUES(turbidity),
                permanganate_index = VALUES(permanganate_index),
                ammonia = VALUES(ammonia),
                total_phosphorus = VALUES(total_phosphorus),
                total_nitrogen = VALUES(total_nitrogen),
                water_quality_class = VALUES(water_quality_class)
        """)
        
        # 第二次分块读取 - 导入水质数据
        total_imported = 0
        chunk_count = 0
        
        chunk_iter = pd.read_csv(CSV_FILE, chunksize=CHUNKSIZE)
        
        for chunk in chunk_iter:
            chunk_count += 1
            
            # 转换时间字段
            chunk['timestamp'] = pd.to_datetime(chunk['timestamp'], errors='coerce')
            
            # 删除无效时间行
            chunk = chunk.dropna(subset=['timestamp'])
            
            if chunk.empty:
                continue
            
            # 标准化站点名称
            chunk['site_name'] = chunk['site_name'].astype(str).str.strip()
            chunk['site_name'] = chunk['site_name'].str.replace(r'\s+', '', regex=True, flags=re.IGNORECASE)
            chunk['site_name'] = chunk['site_name'].str.replace(r'（', '(', regex=True)
            chunk['site_name'] = chunk['site_name'].str.replace(r'）', ')', regex=True)
            chunk['site_name'] = chunk['site_name'].str.strip()
            
            # 只保留需要的字段
            water_columns = [
                'site_name', 'timestamp', 'temperature', 'ph', 'dissolved_oxygen',
                'conductivity', 'turbidity', 'permanganate_index', 'ammonia',
                'total_phosphorus', 'total_nitrogen', 'water_quality_class'
            ]
            chunk = chunk[water_columns]
            
            # 去重
            chunk = chunk.drop_duplicates(subset=['site_name', 'timestamp'], keep='first')
            
            if chunk.empty:
                continue
            
            # 转换为字典列表并清理NaN值
            chunk_data = chunk.to_dict(orient='records')
            for item in chunk_data:
                for key, value in item.items():
                    if pd.isna(value):
                        item[key] = None
            
            # 插入数据
            with engine.begin() as conn:
                conn.execute(insert_water_sql, chunk_data)
            
            total_imported += len(chunk)
            logger.info(f"完成块 {chunk_count} 导入，累计导入：{total_imported} 条")
        
        # 3. 验证数据
        logger.info("\n[3/3] 验证导入结果...")
        with engine.begin() as conn:
            # 检查站点数量
            sites_count = conn.execute(text(f"SELECT COUNT(*) FROM {SITES_TABLE}")).scalar()
            # 检查水质数据数量
            water_count = conn.execute(text(f"SELECT COUNT(*) FROM {WATER_RECORDS_TABLE}")).scalar()
        
        logger.info(f"验证结果：")
        logger.info(f"  - 站点数量：{sites_count}")
        logger.info(f"  - 水质数据：{water_count} 条")
        
        total_duration = time.time() - start_time
        logger.info(f"\n✅ 数据导入完成！总耗时：{total_duration:.2f}秒")
        
    except Exception as e:
        logger.error(f"数据导入失败：{str(e)}")
        logger.error(f"错误类型：{type(e).__name__}")
        import traceback
        logger.error(f"完整错误信息：{traceback.format_exc()}")
        raise
    finally:
        engine.dispose()
        logger.info("数据库连接已关闭")

if __name__ == "__main__":
    import_data()
