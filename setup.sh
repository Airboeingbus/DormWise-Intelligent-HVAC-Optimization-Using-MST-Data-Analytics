#!/bin/bash

echo "============================================"
echo "  DormWise — Setup Script"
echo "============================================"

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 not found. Please install Python 3.9+"
    exit 1
fi

echo "✅ Python3 found: $(python3 --version)"

# Create venv
echo ""
echo "[1/3] Creating virtual environment..."
python3 -m venv venv
echo "✅ venv created"

# Activate and install
echo ""
echo "[2/3] Installing dependencies..."
source venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "✅ Dependencies installed"

# Generate data
echo ""
echo "[3/3] Generating hostel data..."
python backend/utils/data_generator.py
echo "✅ Data ready"

echo ""
echo "============================================"
echo "  Setup complete! To run DormWise:"
echo ""
echo "    source venv/bin/activate"
echo "    python run.py"
echo ""
echo "  Then open: frontend/index.html"
echo "============================================"
