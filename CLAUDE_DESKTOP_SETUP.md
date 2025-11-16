# Claude Desktop Integration Guide

This guide shows you how to use the Run Analysis Skill with Claude Desktop using MotherDuck MCP for seamless multi-device access.

## Overview

With this setup, Claude Desktop can:
- ✅ Analyze your runs with full historical context
- ✅ Create and track training plans
- ✅ Query your MotherDuck database directly
- ✅ Generate insights across all devices
- ✅ Access the same data from anywhere

## Prerequisites

1. **Claude Desktop** installed ([download here](https://claude.ai/download))
2. **MotherDuck account** (free tier available)
3. **Python 3.8+** with virtual environment
4. **This repository** cloned locally

## Step-by-Step Setup

### 1. Get MotherDuck Token

1. Sign up at https://motherduck.com (free tier: 10GB storage)
2. Navigate to https://app.motherduck.com/settings/tokens
3. Create a new token with **read/write** access
4. Copy the token (you'll need it in multiple places)

### 2. Configure Run-Skill

```bash
cd /path/to/run-skill

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure MotherDuck token
cp data/config.json.example data/config.json
# Edit data/config.json and paste your token:
# {
#   "motherduck_token": "YOUR_TOKEN_HERE"
# }
```

### 3. Migrate Your Data (if you have existing data)

If you have existing workout data or JSON files:

```bash
source .venv/bin/activate

# Migrate JSON files to database
python3 scripts/migrate_json_to_db.py

# Upload to MotherDuck cloud
python3 scripts/migrate_to_motherduck.py
```

### 4. Configure Claude Desktop MCP

#### macOS

Edit: `~/Library/Application Support/Claude/claude_desktop_config.json`

#### Windows

Edit: `%APPDATA%\Claude\claude_desktop_config.json`

#### Linux

Edit: `~/.config/Claude/claude_desktop_config.json`

Add the MotherDuck MCP server configuration:

**Option 1: Using full path (recommended - always works)**

First, find where uvx is installed:
```bash
which uvx
```

Then use that full path in the config:

```json
{
  "mcpServers": {
    "motherduck": {
      "command": "/Users/YOUR_USERNAME/.local/bin/uvx",
      "args": [
        "mcp-server-motherduck",
        "--db-path",
        "md:runs_db",
        "--motherduck-token",
        "YOUR_MOTHERDUCK_TOKEN_HERE"
      ]
    }
  }
}
```

**Option 2: Using command name (may require PATH setup)**

```json
{
  "mcpServers": {
    "motherduck": {
      "command": "uvx",
      "args": [
        "mcp-server-motherduck",
        "--db-path",
        "md:runs_db",
        "--motherduck-token",
        "YOUR_MOTHERDUCK_TOKEN_HERE"
      ]
    }
  }
}
```

**Important:**
- Replace `YOUR_MOTHERDUCK_TOKEN_HERE` with your actual MotherDuck token
- Replace `/Users/YOUR_USERNAME/.local/bin/uvx` with the output from `which uvx`
- Common locations: `~/.local/bin/uvx`, `/opt/homebrew/bin/uvx`, `/usr/local/bin/uvx`
- The `uvx` command comes with the `uv` package manager
- If you don't have `uvx`, install it: `pip install uv` or `brew install uv` (macOS)

### 5. Restart Claude Desktop

Completely quit and restart Claude Desktop for the MCP configuration to take effect.

### 6. Verify Setup

In Claude Desktop, try:

```
Can you show me my run statistics from my MotherDuck database?
```

Claude should now have access to your `runs_db` database via MCP!

## Using the Skill with Claude Desktop

### Example Prompts

**Analyze Recent Runs:**
```
Show me my last 10 runs from the database and analyze my training trends
```

**Training Plan:**
```
Based on my historical data in runs_db, create a 16-week training plan
for a sub-1:30 half marathon
```

**VO2 Max Trends:**
```
Query my vo2max_history table and show me how my fitness has progressed
over the last 90 days
```

**Race Predictions:**
```
Based on my recent runs, what are my predicted race times for 5K, 10K,
and half marathon?
```

### How It Works

1. **Claude Desktop** uses the MotherDuck MCP server
2. **MCP server** connects to your `runs_db` database in MotherDuck cloud
3. **Run-Skill scripts** also connect to the same cloud database
4. **All data syncs automatically** between devices

This means:
- Import a run on your laptop → Analyze it on Claude Desktop
- Create a plan in Claude Desktop → See it on your phone
- Update data anywhere → It's everywhere

## Multi-Device Workflow

### Device 1 (Laptop with Run-Skill)

```bash
# Import new workout
source .venv/bin/activate
python3 scripts/parsers/gpx_parser.py path/to/workout.gpx

# Data automatically syncs to MotherDuck
```

### Device 2 (Claude Desktop)

```
Analyze my most recent run from the database
```

Claude Desktop sees the new run immediately via MotherDuck MCP!

## Troubleshooting

### Claude Can't See Database

1. **Check MCP configuration:**
   - Verify `claude_desktop_config.json` is valid JSON
   - Ensure token is correct (no spaces, quotes, etc.)
   - Database name must be `runs_db`

2. **Restart Claude Desktop:**
   - Completely quit (Cmd+Q on Mac)
   - Relaunch from Applications

3. **Check MotherDuck:**
   - Log into https://app.motherduck.com/
   - Verify `runs_db` database exists
   - Check tables: runs, user_profile, training_plans

### Database Empty

Run the migration scripts:

```bash
source .venv/bin/activate
python3 scripts/migrate_json_to_db.py
python3 scripts/migrate_to_motherduck.py
```

### "uvx: command not found"

Install the `uv` package manager:

```bash
# macOS
brew install uv

# Or with pip
pip install uv

# Verify installation
uvx --version
```

Then restart Claude Desktop.

### MCP Server Not Loading

Check Claude Desktop logs:

**macOS:**
```bash
tail -f ~/Library/Logs/Claude/mcp*.log
```

**Windows:**
```
%USERPROFILE%\AppData\Local\Claude\logs\mcp*.log
```

## Privacy & Security

### Is My Data Safe?

Yes! Here's how:

- **Encrypted in transit:** HTTPS/TLS
- **Encrypted at rest:** AES-256
- **Private by default:** Only you can access
- **GDPR/SOC2 compliant:** MotherDuck is certified
- **No training on your data:** Claude doesn't train on MCP data

### Who Can See My Data?

Only you, unless you explicitly share:

1. **You (owner):** Full read/write access
2. **Shared users:** Only if you invite them in MotherDuck settings
3. **Nobody else:** Not MotherDuck staff, not Anthropic, not anyone

### Can I Use Local-Only?

Yes! Skip steps 1-4 and don't add the MCP configuration. Run-Skill works 100% locally without MotherDuck.

## Advanced Configuration

### Multiple Databases

You can have separate databases for different purposes:

```json
{
  "mcpServers": {
    "training_runs": {
      "command": "npx",
      "args": ["-y", "@motherduck/mcp-server-motherduck",
               "md:runs_db?motherduck_token=TOKEN"]
    },
    "race_data": {
      "command": "npx",
      "args": ["-y", "@motherduck/mcp-server-motherduck",
               "md:races_db?motherduck_token=TOKEN"]
    }
  }
}
```

### Read-Only Access

For safety, you can give Claude read-only access:

1. Create a read-only token in MotherDuck
2. Use that token in MCP configuration
3. Claude can analyze but not modify data

## Getting Help

- **Documentation:** See [SKILL.md](SKILL.md) for detailed API docs
- **Issues:** [GitHub Issues](https://github.com/yourusername/run-skill/issues)
- **MotherDuck Help:** https://motherduck.com/docs
- **Claude Help:** https://support.anthropic.com

## What's Next?

Now that you're set up:

1. Import your historical runs
2. Create a training plan
3. Let Claude analyze your progress
4. Get personalized training recommendations

Happy running! 🏃‍♂️💨
