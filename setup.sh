#!/bin/bash
# Installation and Setup Script for Agentic MCTS Audio Drum Separation System

set -e  # Exit on error

echo "🍚 Agentic MCTS Audio Drum Separation System - Setup"
echo "=================================================="
echo ""

# Check for Python 3.12+
echo "1. Checking Python version..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    echo "   ✓ Found Python $PYTHON_VERSION"
else
    echo "   ✗ Python 3.12+ required but not found"
    exit 1
fi

# Check for uv
echo ""
echo "2. Checking for uv package manager..."
if command -v uv &> /dev/null; then
    echo "   ✓ uv found"
else
    echo "   ✗ uv not found. Installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    echo "   ✓ uv installed"
fi

# Check for GOOGLE_API_KEY
echo ""
echo "3. Checking for GOOGLE_API_KEY..."
if [ -z "$GOOGLE_API_KEY" ]; then
    echo "   ⚠ GOOGLE_API_KEY not set in environment"
    echo "   Please set it:"
    echo "     export GOOGLE_API_KEY='your_key_here'"
    echo "   Or add it to your .env file"
else
    echo "   ✓ GOOGLE_API_KEY is set"
fi

# Install dependencies
echo ""
echo "4. Installing Python dependencies..."
uv sync
echo "   ✓ Dependencies installed"

# Create directories
echo ""
echo "5. Creating directories..."
mkdir -p inputs outputs temp cache
echo "   ✓ Directories created"

# Check for RiceDB
echo ""
echo "6. Checking RiceDB server..."
echo "   ⚠ Please ensure RiceDB server is running:"
echo "     cargo run --bin ricedb-server-grpc --features grpc-server"
echo "   Or:"
echo "     cargo run --example http_server --features http-server"

echo ""
echo "=================================================="
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Place audio files in the 'inputs/' directory"
echo "  2. Ensure RiceDB server is running"
echo "  3. Run: python main_orchestrator.py"
echo ""
echo "See QUICKSTART.md for detailed instructions"
echo "=================================================="
