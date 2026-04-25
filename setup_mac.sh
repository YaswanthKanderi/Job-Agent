#!/usr/bin/env bash
# ===================================================================
# Job Agent — Mac one-command setup
#
# Run from the project root:
#     bash setup_mac.sh
# ===================================================================

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

echo ""
echo "=== Job Agent Mac Setup ==="
echo "Project: $PROJECT_DIR"
echo ""

# ---------------------------------------------------- Python check
if ! command -v python3 >/dev/null 2>&1; then
    echo "❌ python3 not found."
    echo ""
    echo "Install it with one of:"
    echo "  brew install python@3.12        # Homebrew (recommended)"
    echo "  https://www.python.org/downloads/"
    exit 1
fi

PY_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "✓ Found Python $PY_VERSION"

# Check version is 3.9+
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || {
    echo "❌ Python 3.9 or later required (you have $PY_VERSION)."
    exit 1
}

# ---------------------------------------------------- Virtualenv
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "✓ venv created"
else
    echo "✓ venv already exists"
fi

# shellcheck source=/dev/null
source venv/bin/activate

# ---------------------------------------------------- Dependencies
echo "Installing dependencies..."
pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet
echo "✓ dependencies installed"

# ---------------------------------------------------- .env
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "✓ created .env from .env.example"
    echo ""
    echo "  ⚠️  Open .env and paste your Anthropic API key:"
    echo "     ANTHROPIC_API_KEY=sk-ant-..."
    echo ""
    echo "  Get one at https://console.anthropic.com/"
else
    echo "✓ .env already exists"
fi

# ---------------------------------------------------- launchd plist
PLIST_TEMPLATE="$PROJECT_DIR/com.jobagent.daily.plist.template"
PLIST_TARGET="$HOME/Library/LaunchAgents/com.jobagent.daily.plist"

if [ -f "$PLIST_TEMPLATE" ]; then
    echo ""
    echo "----------------------------------------"
    echo "Schedule daily run via launchd? [y/N]"
    read -r answer
    if [[ "$answer" =~ ^[Yy]$ ]]; then
        mkdir -p "$HOME/Library/LaunchAgents"
        # Substitute placeholders in the template with real paths
        sed -e "s|__PROJECT_DIR__|$PROJECT_DIR|g" \
            -e "s|__PYTHON_BIN__|$PROJECT_DIR/venv/bin/python|g" \
            "$PLIST_TEMPLATE" > "$PLIST_TARGET"

        # Reload (unload first in case it was registered before)
        launchctl unload "$PLIST_TARGET" 2>/dev/null || true
        launchctl load "$PLIST_TARGET"
        echo "✓ Scheduled daily at 09:00 via launchd."
        echo "   plist: $PLIST_TARGET"
        echo "   logs:  $PROJECT_DIR/daily.log"
        echo ""
        echo "  Manage with:"
        echo "    launchctl list | grep jobagent"
        echo "    launchctl unload $PLIST_TARGET    # disable"
        echo "    launchctl load   $PLIST_TARGET    # re-enable"
    else
        echo "Skipped scheduling. See MAC_SETUP.md to do it later."
    fi
fi

echo ""
echo "----------------------------------------"
echo "✓ Setup complete."
echo ""
echo "Next steps:"
echo "  1. Edit .env and add your ANTHROPIC_API_KEY"
echo "  2. Replace data/master_resume.txt with your real resume"
echo "  3. Replace data/personal_info.json with your real details"
echo "  4. (Optional) python main.py analyze-gaps"
echo "     -> finds gaps; edit data/gap_activities.json with real activities"
echo "  5. Tune config.yaml (keywords, locations, model)"
echo "  6. Run:  source venv/bin/activate && python main.py"
echo ""
