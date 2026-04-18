"""
DormWise — Entry Point
Run this to start the full system.
"""

import os
import sys

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(__file__))

def main():
    print("=" * 60)
    print("  DormWise — Intelligent HVAC Optimization System")
    print("  Hostel Energy Analytics via MST & Graph Theory")
    print("=" * 60)

    # Step 1: Generate data if missing
    if not os.path.exists("data/processed/H1_graph.json"):
        print("\n[1/2] Generating hostel data...")
        from backend.utils.data_generator import generate_all
        generate_all()
    else:
        print("\n[1/2] Hostel data found. Skipping generation.")

    # Step 2: Start API server
    print("\n[2/2] Starting Flask API server on http://localhost:5000")
    print("      Open frontend/index.html in your browser.")
    print("      Press Ctrl+C to stop.\n")

    from backend.api.server import app
    app.run(debug=False, host="0.0.0.0", port=5000)


if __name__ == "__main__":
    main()
