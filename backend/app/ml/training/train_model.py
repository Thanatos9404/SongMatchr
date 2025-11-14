"""Train ML ranking model using LightGBM."""

import asyncio
import os
import pickle
from typing import List, Dict, Any, Tuple
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import ndcg_score, label_ranking_average_precision_score
import lightgbm as lgb
import structlog

from app.db.session import async_session_maker
from app.db.models import TrainingData
from sqlalchemy import select

logger = structlog.get_logger()


class ModelTrainer:
    """Train ranking model using LightGBM."""
    
    def __init__(self):
        """Initialize model trainer."""
        self.model = None
        self.feature_names = []
    
    async def load_training_data(self) -> Tuple[pd.DataFrame, np.ndarray]:
        """Load training data from database.
        
        Returns:
            Tuple of (features DataFrame, labels array)
        """
        async with async_session_maker() as db:
            result = await db.execute(select(TrainingData))
            training_data = result.scalars().all()
        
        if not training_data:
            raise ValueError("No training data found. Run bootstrap_data.py first.")
        
        logger.info("loading_training_data", count=len(training_data))
        
        # Extract features and labels
        features_list = []
        labels = []
        
        for data in training_data:
            features = self._extract_features(
                data.image_features,
                data.track_features,
                data.user_features or {}
            )
            features_list.append(features)
            labels.append(data.label)
        
        # Convert to DataFrame
        df = pd.DataFrame(features_list)
        labels_array = np.array(labels)
        
        self.feature_names = df.columns.tolist()
        
        logger.info("training_data_loaded", samples=len(df), features=len(self.feature_names))
        return df, labels_array
    
    def _extract_features(
        self,
        image_features: Dict[str, Any],
        track_features: Dict[str, Any],
        user_features: Dict[str, Any]
    ) -> Dict[str, float]:
        """Extract features for training.
        
        Args:
            image_features: Image features
            track_features: Track audio features
            user_features: User features
            
        Returns:
            Feature dictionary
        """
        features = {}
        
        # Audio features
        features["valence"] = track_features.get("valence", 0.5)
        features["energy"] = track_features.get("energy", 0.5)
        features["danceability"] = track_features.get("danceability", 0.5)
        features["tempo"] = track_features.get("tempo", 120) / 200.0
        features["acousticness"] = track_features.get("acousticness", 0.5)
        features["instrumentalness"] = track_features.get("instrumentalness", 0.5)
        features["speechiness"] = track_features.get("speechiness", 0.5)
        features["liveness"] = track_features.get("liveness", 0.5)
        
        # Image features
        features["image_energy"] = image_features.get("energy_score", 0.5)
        
        # Mood one-hot encoding
        mood = image_features.get("mood", "happy")
        for m in ["happy", "sad", "energetic", "calm", "romantic", "intense", "chill"]:
            features[f"mood_{m}"] = 1.0 if mood == m else 0.0
        
        # Derived features (interactions)
        features["energy_match"] = 1.0 - abs(features["energy"] - features["image_energy"])
        
        # Valence-mood match
        mood_valence_map = {
            "happy": 0.8,
            "sad": 0.2,
            "energetic": 0.7,
            "calm": 0.5,
            "romantic": 0.6,
            "intense": 0.6,
            "chill": 0.6,
        }
        expected_valence = mood_valence_map.get(mood, 0.5)
        features["valence_mood_match"] = 1.0 - abs(features["valence"] - expected_valence)
        
        # User features
        features["user_has_spotify"] = 1.0 if user_features.get("has_spotify") else 0.0
        features["user_track_count"] = min(user_features.get("track_count", 0) / 1000.0, 1.0)
        
        return features
    
    def train(
        self,
        X: pd.DataFrame,
        y: np.ndarray,
        test_size: float = 0.2,
        validation_size: float = 0.1
    ) -> Dict[str, float]:
        """Train the ranking model.
        
        Args:
            X: Features DataFrame
            y: Labels array
            test_size: Test set proportion
            validation_size: Validation set proportion
            
        Returns:
            Evaluation metrics
        """
        logger.info("starting_model_training", samples=len(X))
        
        # Split data
        X_train_val, X_test, y_train_val, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42
        )
        
        X_train, X_val, y_train, y_val = train_test_split(
            X_train_val, y_train_val, test_size=validation_size, random_state=42
        )
        
        logger.info(
            "data_split",
            train=len(X_train),
            val=len(X_val),
            test=len(X_test)
        )
        
        # Create LightGBM datasets
        train_data = lgb.Dataset(X_train, label=y_train)
        val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
        
        # Parameters for ranking
        params = {
            'objective': 'regression',  # Can use 'lambdarank' if we have query groups
            'metric': ['rmse', 'l2'],
            'boosting_type': 'gbdt',
            'num_leaves': 31,
            'learning_rate': 0.05,
            'feature_fraction': 0.9,
            'bagging_fraction': 0.8,
            'bagging_freq': 5,
            'verbose': 0,
            'max_depth': 6,
        }
        
        # Train
        logger.info("training_lightgbm_model")
        self.model = lgb.train(
            params,
            train_data,
            num_boost_round=500,
            valid_sets=[val_data],
            callbacks=[
                lgb.early_stopping(stopping_rounds=50),
                lgb.log_evaluation(period=50)
            ]
        )
        
        # Evaluate
        metrics = self._evaluate(X_train, y_train, X_val, y_val, X_test, y_test)
        
        logger.info("model_training_complete", metrics=metrics)
        return metrics
    
    def _evaluate(
        self,
        X_train: pd.DataFrame,
        y_train: np.ndarray,
        X_val: pd.DataFrame,
        y_val: np.ndarray,
        X_test: pd.DataFrame,
        y_test: np.ndarray
    ) -> Dict[str, float]:
        """Evaluate model performance.
        
        Args:
            X_train, y_train: Training data
            X_val, y_val: Validation data
            X_test, y_test: Test data
            
        Returns:
            Evaluation metrics
        """
        # Predictions
        y_train_pred = self.model.predict(X_train)
        y_val_pred = self.model.predict(X_val)
        y_test_pred = self.model.predict(X_test)
        
        # Calculate metrics
        # For ranking metrics, we need to reshape for NDCG
        # NDCG expects 2D arrays
        metrics = {}
        
        # RMSE
        from sklearn.metrics import mean_squared_error
        metrics["train_rmse"] = float(np.sqrt(mean_squared_error(y_train, y_train_pred)))
        metrics["val_rmse"] = float(np.sqrt(mean_squared_error(y_val, y_val_pred)))
        metrics["test_rmse"] = float(np.sqrt(mean_squared_error(y_test, y_test_pred)))
        
        # For ranking metrics, group predictions by 5 to simulate top-5 ranking
        def calculate_ranking_metrics(y_true, y_pred, k=5):
            # Group into batches of k
            n_samples = len(y_true)
            n_groups = n_samples // k
            
            if n_groups == 0:
                return 0.0, 0.0
            
            ndcg_scores = []
            map_scores = []
            
            for i in range(n_groups):
                start_idx = i * k
                end_idx = start_idx + k
                
                true_batch = y_true[start_idx:end_idx].reshape(1, -1)
                pred_batch = y_pred[start_idx:end_idx].reshape(1, -1)
                
                # NDCG@k
                try:
                    ndcg = ndcg_score(true_batch, pred_batch, k=k)
                    ndcg_scores.append(ndcg)
                except:
                    pass
                
                # MAP@k
                try:
                    map_val = label_ranking_average_precision_score(true_batch, pred_batch)
                    map_scores.append(map_val)
                except:
                    pass
            
            avg_ndcg = np.mean(ndcg_scores) if ndcg_scores else 0.0
            avg_map = np.mean(map_scores) if map_scores else 0.0
            
            return avg_ndcg, avg_map
        
        # Validation ranking metrics
        val_ndcg, val_map = calculate_ranking_metrics(y_val, y_val_pred)
        metrics["val_ndcg@5"] = float(val_ndcg)
        metrics["val_map@5"] = float(val_map)
        
        # Test ranking metrics
        test_ndcg, test_map = calculate_ranking_metrics(y_test, y_test_pred)
        metrics["test_ndcg@5"] = float(test_ndcg)
        metrics["test_map@5"] = float(test_map)
        
        logger.info("evaluation_complete", metrics=metrics)
        return metrics
    
    def save_model(self, output_path: str):
        """Save trained model to disk.
        
        Args:
            output_path: Path to save model
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        model_data = {
            "model": self.model,
            "feature_names": self.feature_names,
        }
        
        with open(output_path, 'wb') as f:
            pickle.dump(model_data, f)
        
        logger.info("model_saved", path=output_path)
    
    def get_feature_importance(self) -> pd.DataFrame:
        """Get feature importance from trained model.
        
        Returns:
            DataFrame with feature importance
        """
        if not self.model:
            raise ValueError("Model not trained yet")
        
        importance = self.model.feature_importance(importance_type='gain')
        
        df = pd.DataFrame({
            'feature': self.feature_names,
            'importance': importance
        })
        
        df = df.sort_values('importance', ascending=False)
        return df


async def main():
    """Main training function."""
    print("Starting SongMatchr ML Model Training...")
    
    trainer = ModelTrainer()
    
    # Load data
    print("\n1. Loading training data...")
    X, y = await trainer.load_training_data()
    print(f"   Loaded {len(X)} training examples with {len(trainer.feature_names)} features")
    
    # Train
    print("\n2. Training LightGBM model...")
    metrics = trainer.train(X, y)
    
    print("\n3. Training Results:")
    print(f"   Train RMSE: {metrics['train_rmse']:.4f}")
    print(f"   Val RMSE: {metrics['val_rmse']:.4f}")
    print(f"   Test RMSE: {metrics['test_rmse']:.4f}")
    print(f"   Val NDCG@5: {metrics['val_ndcg@5']:.4f}")
    print(f"   Val MAP@5: {metrics['val_map@5']:.4f}")
    print(f"   Test NDCG@5: {metrics['test_ndcg@5']:.4f}")
    print(f"   Test MAP@5: {metrics['test_map@5']:.4f}")
    
    # Feature importance
    print("\n4. Top 10 Feature Importance:")
    importance_df = trainer.get_feature_importance()
    print(importance_df.head(10).to_string(index=False))
    
    # Save model
    output_path = "ml/models/ranker_v1.pkl"
    print(f"\n5. Saving model to {output_path}...")
    trainer.save_model(output_path)
    
    print("\n✅ Model training complete!")


if __name__ == "__main__":
    asyncio.run(main())
