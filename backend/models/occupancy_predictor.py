"""
DormWise Occupancy Predictor
ML model (Random Forest) to predict room occupancy rates by hostel and time.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.preprocessing import LabelEncoder
import json
import os


class OccupancyPredictor:
    """
    Predicts occupancy rate per hostel for a given hour and day.
    Features: hostel_id, hour, day_of_week, is_weekend
    Target: occupancy_rate
    """

    HOSTEL_SCHEDULES = {
        "H1": {"class_start": 8, "class_end": 15, "free_factor": 0.10, "weekend_rate": 0.85},
        "H2": {"class_start": 8, "class_end": 15, "free_factor": 0.25, "weekend_rate": 0.85},
        "H3": {"class_start": 9, "class_end": 13, "free_factor": 0.65, "weekend_rate": 0.85},
    }
    # Mess windows — students leave rooms, dip in room occupancy
    MESS_HOURS = [(7, 9), (12, 14), (19, 21)]

    def __init__(self):
        self.model = RandomForestRegressor(
            n_estimators=100, max_depth=8, random_state=42
        )
        self.le_hostel = LabelEncoder()
        self.le_day = LabelEncoder()
        self.is_trained = False
        self.metrics = {}

    def _load_or_generate_data(self) -> pd.DataFrame:
        """Load CSV data or generate synthetic if not found."""
        dfs = []
        for hostel_id in ["H1", "H2", "H3"]:
            path = f"data/raw/{hostel_id}_occupancy.csv"
            if os.path.exists(path):
                df = pd.read_csv(path)
                dfs.append(df)

        if dfs:
            return pd.concat(dfs, ignore_index=True)

        # Fallback: generate inline
        print("Warning: CSV data not found. Generating inline synthetic data...")
        records = []
        days_of_week = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        for hostel_id, sched in self.HOSTEL_SCHEDULES.items():
            for day_idx, day in enumerate(days_of_week):
                is_weekend = day_idx >= 5
                for hour in range(24):
                    rate = self._rule_based_occupancy(hostel_id, hour, is_weekend)
                    records.append({
                        "hostel": hostel_id,
                        "hour": hour,
                        "day_of_week": day,
                        "is_weekend": int(is_weekend),
                        "occupancy_rate": rate
                    })
        return pd.DataFrame(records)

    def _rule_based_occupancy(self, hostel_id: str, hour: int, is_weekend: bool) -> float:
        sched = self.HOSTEL_SCHEDULES[hostel_id]
        cs, ce, ff = sched["class_start"], sched["class_end"], sched["free_factor"]

        # Mess time check — all students leave rooms to go to H3 mess
        in_mess = any(s <= hour < e for s, e in self.MESS_HOURS)

        if 0 <= hour < 6:
            rate = 0.95
        elif 6 <= hour < 7:
            rate = 0.80
        elif in_mess and 7 <= hour < 9:
            rate = 0.50   # breakfast — rooms emptier
        elif cs <= hour < ce and not is_weekend:
            rate = ff + np.random.uniform(-0.04, 0.04)
        elif in_mess and 12 <= hour < 14:
            rate = 0.40   # lunch dip
        elif in_mess and 19 <= hour < 21:
            rate = 0.50   # dinner dip
        elif ce <= hour < 21:
            rate = 0.82 + np.random.uniform(-0.06, 0.06)
        else:
            rate = 0.90

        if is_weekend:
            if in_mess:
                rate = 0.50
            elif 9 <= hour < 19:
                rate = sched["weekend_rate"] * 0.85 + np.random.uniform(-0.05, 0.05)
            else:
                rate = min(1.0, rate * 1.05)

        return round(np.clip(rate, 0, 1), 3)

    def train(self):
        df = self._load_or_generate_data()

        df["hostel_enc"] = self.le_hostel.fit_transform(df["hostel"])
        df["day_enc"] = self.le_day.fit_transform(df["day_of_week"])

        features = ["hostel_enc", "hour", "day_enc", "is_weekend"]
        X = df[features].values
        y = df["occupancy_rate"].values

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        self.model.fit(X_train, y_train)

        y_pred = self.model.predict(X_test)
        self.metrics = {
            "mae": round(mean_absolute_error(y_test, y_pred), 4),
            "r2": round(r2_score(y_test, y_pred), 4),
            "feature_importances": dict(zip(features, self.model.feature_importances_.tolist()))
        }
        self.is_trained = True
        print(f"Model trained: MAE={self.metrics['mae']} | R²={self.metrics['r2']}")
        return self.metrics

    def predict(self, hostel_id: str, hour: int, day_of_week: str, is_weekend: bool = False) -> float:
        if not self.is_trained:
            self.train()

        hostel_enc = self.le_hostel.transform([hostel_id])[0]
        day_enc = self.le_day.transform([day_of_week])[0]
        X = np.array([[hostel_enc, hour, day_enc, int(is_weekend)]])
        pred = self.model.predict(X)[0]
        return round(float(np.clip(pred, 0, 1)), 3)

    def predict_24h(self, hostel_id: str, day_of_week: str = "Monday") -> list[dict]:
        """Predict occupancy for all 24 hours of a given day."""
        is_weekend = day_of_week in ["Saturday", "Sunday"]
        return [
            {
                "hour": h,
                "occupancy_rate": self.predict(hostel_id, h, day_of_week, is_weekend),
                "label": f"{h:02d}:00"
            }
            for h in range(24)
        ]

    def get_energy_forecast(self, hostel_id: str, day_of_week: str = "Monday") -> list[dict]:
        """Estimate hourly energy consumption based on predicted occupancy."""
        HOSTEL_FANS = {"H1": 125, "H2": 125, "H3": 150}
        FAN_WATTS = 75

        hourly = self.predict_24h(hostel_id, day_of_week)
        for record in hourly:
            fans_active = int(record["occupancy_rate"] * HOSTEL_FANS.get(hostel_id, 100))
            record["fans_active"] = fans_active
            record["energy_kwh"] = round(fans_active * FAN_WATTS / 1000, 3)
            record["waste_kwh"] = round(
                (1 - record["occupancy_rate"]) * HOSTEL_FANS.get(hostel_id, 100) * FAN_WATTS / 1000, 3
            )
        return hourly


if __name__ == "__main__":
    predictor = OccupancyPredictor()
    metrics = predictor.train()
    print("\nModel Metrics:", metrics)

    for hostel in ["H1", "H2", "H3"]:
        forecast = predictor.get_energy_forecast(hostel, "Monday")
        total_kwh = sum(f["energy_kwh"] for f in forecast)
        total_waste = sum(f["waste_kwh"] for f in forecast)
        print(f"\n{hostel} Monday Forecast:")
        print(f"  Total energy: {total_kwh:.2f} kWh")
        print(f"  Wasted energy: {total_waste:.2f} kWh ({100*total_waste/total_kwh:.1f}%)")
