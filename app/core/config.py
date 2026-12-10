"""
应用配置模块
"""
import os
from typing import Dict, Any

# 项目根目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 数据库配置：优先读环境变量，本地默认值仅用于开发
DATABASE_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', '3306')),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', '123456'),
    'database': os.getenv('DB_NAME', 'water_quality_db'),
}

# SQLAlchemy 数据库连接串
DATABASE_URL = f"mysql+pymysql://{DATABASE_CONFIG['user']}:{DATABASE_CONFIG['password']}@{DATABASE_CONFIG['host']}:{DATABASE_CONFIG['port']}/{DATABASE_CONFIG['database']}?charset=utf8mb4"

# 模型路径配置
MODEL_DIR = os.path.join(BASE_DIR, 'models')
CLASSIFICATION_MODEL_PATH = os.path.join(MODEL_DIR, 'classification', 'random_forest.pkl')
CLASSIFICATION_FEATURES_PATH = os.path.join(MODEL_DIR, 'classification', 'feature_names.pkl')
CLASSIFICATION_ENCODER_PATH = os.path.join(MODEL_DIR, 'classification', 'label_encoder.pkl')

REGRESSION_MODEL_PATH = os.path.join(MODEL_DIR, 'regression', 'random_forest_regressor_tp.pkl')
REGRESSION_FEATURES_PATH = os.path.join(MODEL_DIR, 'regression', 'rf_features_tp.pkl')

# 数据文件路径 - 使用项目根目录下的CSV文件
CSV_FILE_PATH = os.path.join(BASE_DIR, 'Water_Quality_2021_2025_Cleaned.csv')

# 预警阈值配置
ALERT_THRESHOLDS: Dict[str, Any] = {
    'ammonia': {
        'warning': 1.0,    # 警告阈值 mg/L
        'danger': 1.5,     # 危险阈值 mg/L
        'critical': 2.0    # 严重阈值 mg/L
    },
    'dissolved_oxygen': {
        'warning': 5.0,    # 低于此值警告
        'danger': 3.0,
        'critical': 2.0
    },
    'ph': {
        'min': 6.0,
        'max': 9.0
    },
    'permanganate_index': {
        'warning': 6.0,
        'danger': 10.0,
        'critical': 15.0
    },
    'total_phosphorus': {
        'warning': 0.2,
        'danger': 0.3,
        'critical': 0.4
    },
    'total_nitrogen': {
        'warning': 1.0,
        'danger': 1.5,
        'critical': 2.0
    }
}

# 水质等级定义
WATER_QUALITY_CLASSES = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', '劣Ⅴ']
GOOD_QUALITY_CLASSES = ['Ⅰ', 'Ⅱ', 'Ⅲ']  # 优良水质

# 仿真配置
SIMULATION_CONFIG = {
    'update_interval': 1,      # 更新间隔（秒）
    'window_size': 24,         # 预测窗口大小（小时）
    'forecast_horizon': 4,     # 预测未来时长（小时）
    'data_interval_hours': 4   # 数据采集间隔（小时）
}

# 特征列名映射
FEATURE_COLUMNS = {
    'temperature': '温度',
    'ph': 'pH',
    'dissolved_oxygen': '溶解氧',
    'conductivity': '电导率',
    'turbidity': '浊度',
    'permanganate_index': '高锰酸盐指数',
    'ammonia': '氨氮',
    'total_phosphorus': '总磷',
    'total_nitrogen': '总氮'
}

# 特征列表（用于模型输入）
FEATURE_LIST = [
    'temperature', 'ph', 'dissolved_oxygen', 'conductivity',
    'turbidity', 'permanganate_index', 'ammonia', 
    'total_phosphorus', 'total_nitrogen'
]
