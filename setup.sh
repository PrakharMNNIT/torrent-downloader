#!/bin/bash
# Setup script for torrent_downloader project
# This creates an isolated Python environment and installs dependencies

set -e  # Exit on error

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$PROJECT_DIR/venv"

echo "🔧 Setting up Torrent Downloader environment..."

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python 3.8+"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo "✅ Found Python $PYTHON_VERSION"

# Create virtual environment if it doesn't exist
if [ ! -d "$VENV_DIR" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
    echo "✅ Virtual environment created at $VENV_DIR"
else
    echo "⚠️  Virtual environment already exists"
fi

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source "$VENV_DIR/bin/activate"

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip > /dev/null

# Install dependencies
if [ "$1" = "--dev" ]; then
    echo "📚 Installing development dependencies..."
    pip install -r requirements-dev.txt
else
    echo "📚 Installing production dependencies..."
    pip install -r requirements.txt
fi

echo ""
echo "✅ Setup complete!"
echo ""
echo "📖 To activate the environment manually:"
echo "   source venv/bin/activate"
echo ""
echo "🚀 To run the application:"
echo "   source venv/bin/activate"
echo "   python -m torrent_downloader"
echo ""
echo "🧪 To run tests:"
echo "   source venv/bin/activate"
echo "   pytest"
echo ""
echo "🔚 To deactivate:"
echo "   deactivate"
