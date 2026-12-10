"""
机器学习模型加载器
使用单例模式确保模型只加载一次
"""
import os
import pickle
import joblib  # 【修改】使用 joblib 替代 pickle，与保存模型的库保持一致
import logging
from typing import Optional, Dict, Any, List
import numpy as np

logger = logging.getLogger(__name__)


class ModelLoader:
    """
    单例模式的模型加载器
    负责加载和管理所有机器学习模型
    """
    _instance: Optional['ModelLoader'] = None
    _initialized: bool = False
    
    def __new__(cls) -> 'ModelLoader':
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if ModelLoader._initialized:
            return
        
        self.classification_model = None
        self.classification_features: List[str] = []
        self.label_encoder = None
        
        self.regression_model = None
        self.regression_features: List[str] = []
        
        self._load_models()
        ModelLoader._initialized = True
    
    def reload_models(self):
        """强制重新加载所有模型（用于模型更新后）"""
        logger.info("强制重新加载所有模型...")
        self.classification_model = None
        self.classification_features = []
        self.label_encoder = None
        self.regression_model = None
        self.regression_features = []
        self._load_models()
        logger.info("模型重新加载完成")
    
    def _load_models(self):
        """加载所有模型"""
        from app.core.config import (
            CLASSIFICATION_MODEL_PATH,
            CLASSIFICATION_FEATURES_PATH,
            CLASSIFICATION_ENCODER_PATH,
            REGRESSION_MODEL_PATH,
            REGRESSION_FEATURES_PATH
        )
        
        # 加载分类模型
        try:
            if os.path.exists(CLASSIFICATION_MODEL_PATH):
                # with open(CLASSIFICATION_MODEL_PATH, 'rb') as f:
                #     self.classification_model = pickle.load(f)
                self.classification_model = joblib.load(CLASSIFICATION_MODEL_PATH) # 【修改】使用 joblib 加载模型
                logger.info(f"分类模型加载成功: {CLASSIFICATION_MODEL_PATH}")
            
            if os.path.exists(CLASSIFICATION_FEATURES_PATH):
                # with open(CLASSIFICATION_FEATURES_PATH, 'rb') as f:
                #     self.classification_features = pickle.load(f)
                self.classification_features = joblib.load(CLASSIFICATION_FEATURES_PATH)
                logger.info(f"分类特征加载成功: {len(self.classification_features)} 个特征")
            
            if os.path.exists(CLASSIFICATION_ENCODER_PATH):
                # with open(CLASSIFICATION_ENCODER_PATH, 'rb') as f:
                #     self.label_encoder = pickle.load(f)
                self.label_encoder = joblib.load(CLASSIFICATION_ENCODER_PATH)
                logger.info("标签编码器加载成功")
        except Exception as e:
            logger.error(f"加载分类模型失败: {e}")
        
        # 加载回归模型
        try:
            if os.path.exists(REGRESSION_MODEL_PATH):
                # with open(REGRESSION_MODEL_PATH, 'rb') as f:
                #     self.regression_model = pickle.load(f)
                self.regression_model = joblib.load(REGRESSION_MODEL_PATH)
                logger.info(f"回归模型加载成功: {REGRESSION_MODEL_PATH}")
            
            if os.path.exists(REGRESSION_FEATURES_PATH):
                # with open(REGRESSION_FEATURES_PATH, 'rb') as f:
                #     self.regression_features = pickle.load(f)
                self.regression_features = joblib.load(REGRESSION_FEATURES_PATH)
                logger.info(f"回归特征加载成功: {len(self.regression_features)} 个特征")
        except Exception as e:
            logger.error(f"加载回归模型失败: {e}")
    
    def classify_water_quality(self, features: Dict[str, float]) -> Dict[str, Any]:
        """
        使用分类模型预测水质等级
        
        Args:
            features: 包含9个水质参数的字典
            
        Returns:
            包含预测结果和置信度的字典
        """
        if self.classification_model is None:
            return {'error': '分类模型未加载', 'class': None, 'probabilities': {}}
        
        try:
            # 构建特征向量
            feature_vector = []
            for feat in self.classification_features:
                if feat in features:
                    feature_vector.append(features[feat])
                else:
                    # 尝试映射列名
                    mapped_name = self._map_feature_name(feat)
                    if mapped_name in features:
                        feature_vector.append(features[mapped_name])
                    else:
                        feature_vector.append(0.0)
            
            # 使用 DataFrame 来避免 feature names warning
            import pandas as pd
            X = pd.DataFrame([feature_vector], columns=self.classification_features)
            
            # 预测
            prediction = self.classification_model.predict(X)[0]
            probabilities = self.classification_model.predict_proba(X)[0]
            
            # 解码标签
            if self.label_encoder is not None:
                # 检查label_encoder类型
                if hasattr(self.label_encoder, 'inverse_transform'):
                    # 是LabelEncoder对象
                    predicted_class = self.label_encoder.inverse_transform([prediction])[0]
                    class_names = self.label_encoder.classes_
                elif isinstance(self.label_encoder, np.ndarray):
                    # 是numpy数组，直接作为类别名称列表
                    predicted_class = str(self.label_encoder[int(prediction)])
                    class_names = self.label_encoder
                else:
                    # 其他情况，尝试直接使用
                    predicted_class = str(prediction)
                    class_names = [str(i) for i in range(len(probabilities))]
            else:
                predicted_class = str(prediction)
                class_names = [str(i) for i in range(len(probabilities))]
            
            # 构建概率字典
            prob_dict = {
                str(cls): float(prob) 
                for cls, prob in zip(class_names, probabilities)
            }
            
            return {
                'class': predicted_class,
                'confidence': float(max(probabilities)),
                'probabilities': prob_dict
            }
        except Exception as e:
            logger.error(f"分类预测失败: {e}")
            return {'error': str(e), 'class': None, 'probabilities': {}}
    
    def predict_total_phosphorus(self, features: Dict[str, float]) -> Dict[str, Any]:
        """
        使用回归模型预测总磷浓度
        
        Args:
            features: 包含特征的字典
            
        Returns:
            包含预测值的字典
        """
        if self.regression_model is None:
            return {'error': '回归模型未加载', 'prediction': None}
        
        try:
            # 构建特征向量
            feature_vector = []
            for feat in self.regression_features:
                if feat in features:
                    feature_vector.append(features[feat])
                else:
                    mapped_name = self._map_feature_name(feat)
                    if mapped_name in features:
                        feature_vector.append(features[mapped_name])
                    else:
                        feature_vector.append(0.0)
            
            # 使用 DataFrame 来避免 feature names warning
            import pandas as pd
            X = pd.DataFrame([feature_vector], columns=self.regression_features)
            prediction = self.regression_model.predict(X)[0]
            
            return {
                'prediction': float(prediction),
                'unit': 'mg/L'
            }
        except Exception as e:
            logger.error(f"回归预测失败: {e}")
            return {'error': str(e), 'prediction': None}
    
    def _map_feature_name(self, name: str) -> str:
        """特征名映射"""
        mapping = {
            'temperature': 'temperature',
            'ph': 'ph',
            'dissolved_oxygen': 'dissolved_oxygen',
            'do': 'dissolved_oxygen',
            'conductivity': 'conductivity',
            'turbidity': 'turbidity',
            'permanganate_index': 'permanganate_index',
            'ammonia': 'ammonia',
            'total_phosphorus': 'total_phosphorus',
            'total_nitrogen': 'total_nitrogen'
        }
        return mapping.get(name.lower(), name)


# 全局模型加载器实例
def get_model_loader() -> ModelLoader:
    """获取模型加载器单例"""
    return ModelLoader()
