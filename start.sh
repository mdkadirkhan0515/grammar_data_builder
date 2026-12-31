
#!/data/data/com.termux/files/usr/bin/bash

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

cd "$PROJECT_DIR"

echo "======================================"
echo "     Grammar Data Builder"
echo "======================================"

# Check Python
if ! command -v python >/dev/null 2>&1; then
    echo "ERROR: Python is not installed."
    echo "Install Python using: pkg install python"
    exit 1
fi

# Install dependencies
echo ""
echo "[1/3] Checking dependencies..."

python -m pip install -r requirements.txt

# Create required directories
echo ""
echo "[2/3] Preparing project directories..."

mkdir -p staging
mkdir -p logs
mkdir -p data/daily
mkdir -p data/level_1
mkdir -p data/level_2
mkdir -p data/level_3

# Start application
echo ""
echo "[3/3] Starting Grammar Data Builder..."

echo ""
echo "Open this address in your browser:"
echo "http://127.0.0.1:8765"
echo ""
echo "Press CTRL+C to stop the server."
echo ""

python builder.py

