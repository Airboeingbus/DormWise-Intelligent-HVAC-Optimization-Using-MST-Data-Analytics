"""
DormWise Energy Estimator
Estimates fan energy consumption per room and cluster based on occupancy and thermal load.
"""

import numpy as np


FAN_WATTAGE = 75        # watts per ceiling fan
HOURS_PER_DAY = 24
KWH_COST_INR = 8.0      # ₹8 per kWh (approximate Indian college rate)


class EnergyEstimator:
    """
    Estimates and reports energy consumption per room, per zone, per hostel.
    """

    def __init__(self, rooms: list[dict]):
        self.rooms = rooms

    def estimate_room_daily(self, room: dict, occupancy_rate: float) -> dict:
        """Estimate daily energy for a single room."""
        fans = room.get("fans", 3)
        fans_active = int(fans * occupancy_rate)
        fans_wasted = fans - fans_active

        kwh_used = fans_active * FAN_WATTAGE * HOURS_PER_DAY / 1000
        kwh_wasted = fans_wasted * FAN_WATTAGE * HOURS_PER_DAY / 1000
        cost_inr = kwh_used * KWH_COST_INR

        return {
            "room_id": room["room_id"],
            "fans_total": fans,
            "fans_active": fans_active,
            "fans_wasted": fans_wasted,
            "kwh_used": round(kwh_used, 3),
            "kwh_wasted": round(kwh_wasted, 3),
            "cost_inr": round(cost_inr, 2),
            "waste_pct": round(kwh_wasted / (kwh_used + kwh_wasted + 1e-9) * 100, 1)
        }

    def hostel_daily_summary(self, occupancy_rates: dict[str, float]) -> dict:
        """
        occupancy_rates: {room_id: rate}
        Returns hostel-level daily energy summary.
        """
        results = []
        for room in self.rooms:
            rate = occupancy_rates.get(room["room_id"], 0.5)
            results.append(self.estimate_room_daily(room, rate))

        total_kwh = sum(r["kwh_used"] for r in results)
        total_waste = sum(r["kwh_wasted"] for r in results)
        total_cost = sum(r["cost_inr"] for r in results)

        return {
            "total_rooms": len(results),
            "total_kwh_used": round(total_kwh, 2),
            "total_kwh_wasted": round(total_waste, 2),
            "total_cost_inr": round(total_cost, 2),
            "overall_efficiency_pct": round((1 - total_waste / (total_kwh + total_waste + 1e-9)) * 100, 1),
            "worst_rooms": sorted(results, key=lambda x: x["kwh_wasted"], reverse=True)[:5],
            "room_details": results
        }

    def savings_projection(self, current_waste_pct: float, target_pct: float, total_fans: int) -> dict:
        """Project monthly and annual savings from reducing waste."""
        current_kwh_day = total_fans * FAN_WATTAGE * HOURS_PER_DAY / 1000
        wasted_now = current_kwh_day * (current_waste_pct / 100)
        wasted_target = current_kwh_day * (target_pct / 100)
        savings_day = wasted_now - wasted_target

        return {
            "current_waste_kwh_day": round(wasted_now, 2),
            "target_waste_kwh_day": round(wasted_target, 2),
            "savings_kwh_day": round(savings_day, 2),
            "savings_kwh_month": round(savings_day * 30, 2),
            "savings_kwh_year": round(savings_day * 365, 2),
            "savings_inr_month": round(savings_day * 30 * KWH_COST_INR, 2),
            "savings_inr_year": round(savings_day * 365 * KWH_COST_INR, 2),
            "co2_saved_kg_year": round(savings_day * 365 * 0.82, 2)  # Indian grid ~0.82 kg CO2/kWh
        }


if __name__ == "__main__":
    # Quick demo
    demo_rooms = [
        {"room_id": f"H1-F1-R{i:03d}", "fans": 3}
        for i in range(1, 101)
    ]
    estimator = EnergyEstimator(demo_rooms)
    occ = {r["room_id"]: np.random.uniform(0.4, 1.0) for r in demo_rooms}
    summary = estimator.hostel_daily_summary(occ)
    print(f"Total kWh used: {summary['total_kwh_used']}")
    print(f"Total wasted: {summary['total_kwh_wasted']}")
    print(f"Efficiency: {summary['overall_efficiency_pct']}%")
    print(f"Cost: ₹{summary['total_cost_inr']}")

    proj = estimator.savings_projection(28, 10, 300)
    print(f"\nSavings if waste reduced from 28% to 10%:")
    print(f"  Monthly: ₹{proj['savings_inr_month']}")
    print(f"  Annual:  ₹{proj['savings_inr_year']}")
    print(f"  CO2 saved: {proj['co2_saved_kg_year']} kg/year")
