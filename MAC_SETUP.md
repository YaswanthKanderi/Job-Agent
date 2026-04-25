# Mac Setup Guide

This project is pure Python — anything macOS supports works. The only Mac-specific bits are convenience: a one-command setup script, and native `launchd` scheduling for the daily run.

## Tested on

- macOS 14 (Sonoma) and later, both Apple Silicon and Intel
- Python 3.9+ (3.11 or 3.12 recommended)

---

## Quick setup (one command)

From a Terminal in the project folder:

```bash
chmod +x setup_mac.sh
./setup_mac.sh
```

The script will:

1. Verify you have Python 3.9+
2. Create a virtual environment in `./venv`
3. Install all dependencies
4. Create `.env` from the template
5. Optionally install a `launchd` job that runs the agent every day at 9:00 AM

After it finishes:

1. Open `.env` and paste your Anthropic API key (get one at https://console.anthropic.com/)
2. Edit `data/master_resume.txt` with your real resume
3. Edit `data/personal_info.json` with your real details
4. Tune `config.yaml` (keywords, locations, model, etc.)

Then run it:

```bash
source venv/bin/activate
python main.py
```

---

## Manual setup

If you prefer not to run the script:

```bash
# 1. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 3. Configure
cp .env.example .env
# Edit .env, data/master_resume.txt, data/personal_info.json, config.yaml

# 4. Run
python main.py
```

---

## Daily scheduling on Mac

You have two options. **launchd** is the modern macOS way and is what `setup_mac.sh` configures automatically.

### Option A — launchd (recommended)

The setup script handles this for you. To do it manually:

```bash
# Generate the plist with your paths filled in
sed -e "s|__PROJECT_DIR__|$(pwd)|g" \
    -e "s|__PYTHON_BIN__|$(pwd)/venv/bin/python|g" \
    com.jobagent.daily.plist.template \
    > ~/Library/LaunchAgents/com.jobagent.daily.plist

# Load it
launchctl load ~/Library/LaunchAgents/com.jobagent.daily.plist
```

To check status: `launchctl list | grep jobagent`
To stop:        `launchctl unload ~/Library/LaunchAgents/com.jobagent.daily.plist`
To re-enable:   `launchctl load ~/Library/LaunchAgents/com.jobagent.daily.plist`

Logs are written to `daily.log` in the project folder.

To change the schedule, edit `~/Library/LaunchAgents/com.jobagent.daily.plist` and change the `Hour`/`Minute` keys, then `unload` and `load` it again.

### Option B — cron (also works on Mac)

If you prefer cron:

```bash
crontab -e
```

Add (replace `/full/path/to/job-agent` with the real path):

```cron
0 9 * * * cd /full/path/to/job-agent && /full/path/to/job-agent/venv/bin/python main.py >> daily.log 2>&1
```

Note: macOS may prompt the first time cron tries to access files in folders like Desktop or Documents. Grant Full Disk Access to `cron` in System Settings → Privacy & Security if you hit permission errors. Putting the project in your home folder (e.g. `~/job-agent`) avoids this entirely.

---

## Troubleshooting

**`command not found: python3`**
Install Python: `brew install python@3.12` (Homebrew) or download from python.org.

**Apple Silicon (M1/M2/M3) note**
Homebrew on Apple Silicon installs to `/opt/homebrew/bin` instead of `/usr/local/bin`. The plist template includes both in the `PATH`, so this is handled automatically. If you see "command not found" in `daily.log`, your Homebrew Python may be in a non-standard location — point the plist's `__PYTHON_BIN__` directly at the venv's Python.

**The launchd job runs but logs an `ANTHROPIC_API_KEY not found` error**
The agent reads `.env` from the project folder. Make sure `.env` exists and has your key. The plist sets `WorkingDirectory` correctly so this should just work.

**The Mac is asleep when the schedule fires**
By default, launchd skips runs while asleep. If you want it to catch up after wake, edit the plist and change `RunAtLoad` to `<true/>` — but be aware this also runs once when you reboot.

**Verify the plist is registered**
```bash
launchctl list | grep jobagent
# You should see:
# -    0    com.jobagent.daily
```

**See the next scheduled run time**
```bash
launchctl print gui/$UID/com.jobagent.daily | grep -A1 schedule
```
