#!/bin/bash
# ANTIGRAVITY — Setup Script
# Run: chmod +x setup.sh && ./setup.sh

set -e

echo "=== ANTIGRAVITY Setup ==="

# 1. Fix Homebrew permissions
echo "Fixing Homebrew permissions..."
sudo chown -R $(whoami) /opt/homebrew 2>/dev/null || true

# 2. Install Python 3.12
echo "Installing Python 3.12..."
brew install python@3.12 2>/dev/null || echo "Python 3.12 already installed"

# Find the Python binary
PYTHON=$(brew --prefix python@3.12)/bin/python3.12
if [ ! -f "$PYTHON" ]; then
    PYTHON=$(which python3.12 2>/dev/null || which python3.11 2>/dev/null || which python3 2>/dev/null)
fi
echo "Using Python: $PYTHON"
$PYTHON --version

# 3. Create virtual environment
echo "Creating virtual environment..."
rm -rf venv
$PYTHON -m venv venv
source venv/bin/activate

# 4. Upgrade pip
pip install --upgrade pip

# 5. Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

echo ""
echo "=== Setup Complete ==="
echo ""
echo "To test the agent (console mode — no phone needed):"
echo "  source venv/bin/activate"
echo "  python agent.py console"
echo ""
echo "To run the agent (production — listens for calls):"
echo "  source venv/bin/activate"
echo "  python agent.py start"
echo ""
