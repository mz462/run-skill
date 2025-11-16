---
name: run-analysis
description: Analyze running workouts from FIT/GPX files with training science insights
---

# Run Analysis Skill

A comprehensive running performance analysis tool that parses workout files, stores data in DuckDB, and generates insights using established training science principles (Jack Daniels VDOT, Pfitzinger HR zones).

## When to Use This Skill

This skill activates when:
- User uploads a `.fit` or `.gpx` file
- User asks to "analyze my run" or similar
- User mentions running performance, training analysis, or workout stats
- User asks about training paces, race predictions, or VO2 max
- User wants to see training history or progress

## What This Skill Does

1. **Parses workout files** accurately:
   - FIT files (Garmin, Apple Watch via apps) - full telemetry with HR data
   - GPX files (Apple Health exports) - GPS, pace, elevation

2. **Stores data persistently** in DuckDB for historical tracking

3. **Analyzes performance** using training science:
   - Jack Daniels' VDOT system for training paces
   - Pfitzinger HR zones
   - Pacing analysis (splits, consistency, negative splits)
   - Elevation impact assessment
   - Comparison to similar historical runs

4. **Provides context-aware insights**:
   - Detects run type (easy, tempo, long, intervals, recovery)
   - Identifies highlights and achievements
   - Compares to historical performance
   - Generates actionable recommendations

5. **Generates comprehensive reports** in markdown

## Available Commands

The skill includes a CLI tool (`./run-analysis`) with these commands:

```bash
# Training summary
./run-analysis summary [days]       # Default: last 30 days

# Analyze runs
./run-analysis latest                # Analyze most recent run
./run-analysis run <id>             # Analyze specific run by ID

# Statistics
./run-analysis stats                 # Show database statistics

# Training science
./run-analysis paces <vdot>         # Calculate training paces and race predictions

# Import workouts
./run-analysis import <file.gpx>    # Import a single GPX file

# Training plan management (NEW!)
./run-analysis plan create          # Create training plan (interactive)
./run-analysis plan status          # Show current plan status
./run-analysis plan delete          # Delete training plan
```

## How to Use (for Claude)

### 1. When User Uploads a Workout File

```python
# Detect file type
if file_path.endswith('.gpx'):
    from scripts.parsers.gpx_parser import parse_gpx_file
    run_data = parse_gpx_file(file_path)
elif file_path.endswith('.fit'):
    from scripts.parsers.fit_parser import parse_fit_file
    run_data = parse_fit_file(file_path)

# Store in database
from scripts.db_manager import RunDatabaseManager
db = RunDatabaseManager()
run_id = db.insert_run(run_data)
db.close()

# Analyze the run
from scripts.run_analyzer import RunAnalyzer
analyzer = RunAnalyzer()
analysis = analyzer.analyze_run(run_id)
analyzer.close()

# Generate report
from scripts.report_generator import ReportGenerator
report = ReportGenerator.generate_run_report(analysis)
print(report)
```

### 2. When User Asks for Training Summary

```python
from scripts.run_analyzer import RunAnalyzer
from scripts.report_generator import ReportGenerator

analyzer = RunAnalyzer()
stats = analyzer.get_summary_stats(days=30)
recent = analyzer.db.get_recent_runs(limit=10)

report = ReportGenerator.generate_summary_report(stats, recent)
print(report)
analyzer.close()
```

### 3. When User Asks for Training Paces

```python
from scripts.training_science import TrainingScience

# Ask user for VDOT or calculate from recent race
vdot = 50  # Example

# Get training paces
paces = TrainingScience.get_training_paces(vdot)

# Get race predictions
races = TrainingScience.estimate_race_times(vdot)

# Format and present to user
for zone_name, zone_data in paces.items():
    print(f"{zone_name}: {zone_data['description']}")
    # ... format pace information
```

### 4. When User Asks About Progress

```python
from scripts.run_analyzer import RunAnalyzer

analyzer = RunAnalyzer()

# Get runs from specific period
from datetime import datetime, timedelta
start_date = datetime.now() - timedelta(days=90)
runs = analyzer.db.get_runs_by_date_range(start_date, datetime.now())

# Analyze trends
# - Total distance per month
# - Average pace trends
# - Frequency changes
# Present insights to user

analyzer.close()
```

## Database Schema

The skill maintains a DuckDB database (local or cloud via MotherDuck) with:

**Run Data:**
- **runs** table: Core workout data (distance, time, pace, HR, elevation, etc.)
- **splits** table: Kilometer/mile splits with HR data
- **hr_zones** table: Time in each HR zone per run
- **vo2max_history** table: VO2 max measurements over time

**User Data (synced to cloud):**
- **user_profile** table: User settings, physiology, PRs, preferences
- **training_plans** table: Training plan details (goal, dates, phases)
- **training_plan_phases** table: Individual phase configuration

All data automatically syncs to MotherDuck cloud when token is configured, enabling multi-device access.

## User Profile

**Now stored in database** (previously in `user_profile.json`).

Access via `RunDatabaseManager`:
```python
db = RunDatabaseManager()
profile = db.get_user_profile()

# Update profile
db.upsert_user_profile({
    'name': 'John Doe',
    'max_hr': 185,
    'vo2max_current': 54.2
})
```

Profile structure:

```json
{
  "name": "Runner",
  "units": {
    "pace": "min_per_km",
    "distance": "km",
    "temperature": "fahrenheit"
  },
  "physiology": {
    "max_hr": null,
    "resting_hr": null,
    "vo2max_current": null
  },
  "training": {
    "current_phase": "base",
    "weekly_volume_target_km": null,
    "race_goal": null
  },
  "personal_records": {
    "5k": null,
    "10k": null,
    "half_marathon": null,
    "marathon": null
  }
}
```

Prompt user to update profile for personalized insights.

## Training Science Reference

### VDOT (Jack Daniels)

VDOT represents aerobic fitness. Calculate from race performance:

```python
from scripts.training_science import TrainingScience

vdot = TrainingScience.calculate_vdot(
    distance_km=21.1,    # Half marathon
    time_sec=5460        # 1:31:00
)
# Returns: ~63.5 VDOT
```

### Training Paces

Based on VDOT, get optimal training paces for:
- Easy runs (conversational pace)
- Marathon pace
- Threshold/Tempo (lactate threshold)
- Intervals (VO2 max)
- Repetitions (speed work)

### Heart Rate Zones (Pfitzinger)

Calculate HR zones from max HR (and optionally resting HR):

```python
hr_zones = TrainingScience.calculate_hr_zones_pfitzinger(
    max_hr=185,
    resting_hr=60
)
```

Returns zones for: recovery, general aerobic, endurance, lactate threshold, VO2 max

## Example Interactions

### Example 1: Analyze Uploaded Run

```
User: Analyze this run [uploads run.fit]
Claude: I'll analyze your workout.

[Parses FIT file, stores in database, generates analysis]

# Run Analysis Report
**Date:** 2025-11-16 | **Type:** Easy

## Summary
- **Distance:** 10.31 km
- **Time:** 1:24:29 (moving: 1:02:30)
- **Pace:** 8:12/km (moving: 6:03/km)
- **Elevation:** +107m
- **Heart Rate:** 145 bpm avg (max: 172)

## Highlights
- Significant elevation gain: 107m
- Strong aerobic control - HR stayed in Zone 2

[... rest of report ...]
```

### Example 2: Training Summary

```
User: How has my training been going?
Claude: Let me pull up your training summary.

[Generates 30-day summary report with stats and recent runs table]
```

### Example 3: Training Paces

```
User: What should my training paces be?
Claude: I'll calculate your training paces. First, let me check your recent race results or VDOT.

[Finds recent race in database, calculates VDOT]

Based on your half marathon PR (1:31:00), your VDOT is 63.5.

Here are your training paces:
- Easy: 5:00-6:15/km
- Tempo: 4:10-4:25/km
- Intervals: 3:40-3:52/km

[... full pace table ...]
```

## Error Handling

- If file parsing fails, inform user about file format issues
- If no historical data exists, explain what analysis is limited
- If HR data missing from GPX files, explain and suggest FIT export
- Handle duplicate imports gracefully (skip with message)

## Tips for Claude

1. **Always use CLI when possible** for simple operations - it's tested and reliable
2. **Check data availability** before analysis - GPX has no HR data
3. **Be conversational** - explain training science concepts in accessible way
4. **Proactive insights** - if user asks about one run, mention trends if interesting
5. **Respect units** - check user profile for pace/distance preferences
6. **Context matters** - a 6:00/km pace on flat vs hilly terrain is very different

## Dependencies

All required packages are in the virtual environment (`.venv`):
- `duckdb` - Database
- `fitparse` - FIT file parsing
- `pandas`, `numpy` - Data processing

Activate with: `source .venv/bin/activate`

## Project Structure

```
run-skill/
├── SKILL.md                 # This file
├── run-analysis            # CLI tool
├── scripts/
│   ├── db_manager.py       # Database operations
│   ├── run_analyzer.py     # Analysis engine
│   ├── report_generator.py # Report formatting
│   ├── training_science.py # VDOT, HR zones, etc.
│   ├── historical_import.py # Bulk import
│   └── parsers/
│       ├── fit_parser.py   # FIT file parsing
│       └── gpx_parser.py   # GPX file parsing
├── data/
│   ├── runs.duckdb         # Main database
│   └── user_profile.json   # User configuration
└── design.md               # Technical design doc
```

## Training Plan Feature (NEW!)

The skill now includes comprehensive training plan management that provides **context-aware analysis**:

### Creating a Training Plan

Use the interactive CLI:
```bash
./run-analysis plan create
```

This walks the user through:
1. Plan details (name, goal race, distance, date, target time)
2. Training phases (base, build, peak, taper, recovery)
3. Phase details (weekly volume, long run targets, key workouts)

Plans are stored in `data/training_plan.json`.

### Plan-Aware Analysis

Once a plan is created, **all run analyses automatically include:**

**Training Context Section:**
- Current phase and week number
- Phase focus and goals
- Weekly volume targets vs. actual
- Race countdown and goal time
- VO2 max trajectory

**Enhanced Insights:**
- Phase-specific guidance (e.g., "Recovery phase - Week 2/4")
- Volume tracking against targets
- Strategic recommendations based on plan
- VO2 max progress toward historical peaks

**Next Workout Prescriptions:**
- Specific workouts based on what's needed in the current phase
- Volume calculations to meet weekly targets
- Recovery recommendations based on recent efforts

### Historical Data Leverage

The enhanced analysis engine now uses:
- **VO2 max trend tracking** (90-day trends, improvements, predictions)
- **Personal records** for all standard distances
- **Pace distribution** analysis
- **Weekly volume patterns**
- **Similar run comparisons** with percentile rankings
- **HR zone distributions** from FIT files

### New Database Methods

Added comprehensive query methods for recommendations:
- `get_vo2max_history()` - Track VO2 max over time
- `get_vo2max_trend()` - Calculate fitness trends
- `get_personal_records()` - Find PRs for standard distances
- `get_similar_runs()` - Find comparable workouts
- `get_weekly_volume()` - Volume tracking
- `get_pace_distribution()` - Pace analysis
- `get_longest_runs()` / `get_fastest_runs()` - Achievement tracking

## Cloud Sync with MotherDuck (NEW!)

The skill now supports **automatic cloud sync** using MotherDuck, enabling multi-device access and cloud backup.

### Quick Setup (Works with Claude Desktop!)

**One command setup:**
```bash
./run-analysis cloud setup
```

This will:
1. Prompt for your MotherDuck token
2. Save it to `data/config.json`
3. Enable automatic cloud sync

**Get your token:**
- Sign up: https://motherduck.com (free tier: 10GB)
- Get token: https://app.motherduck.com/settings/tokens

### Advanced Setup (CLI Power Users)

**Option 1: Environment Variable**
```bash
export MOTHERDUCK_TOKEN="your_token_here"
```

**Option 2: Config File** (better for Claude Desktop)
```bash
./run-analysis cloud setup
```

Token is stored in `data/config.json` and works across all sessions.

### Migration (One-Time)

After setup, migrate your local data to cloud:
```bash
source .venv/bin/activate
python3 scripts/migrate_to_motherduck.py
```

### How It Works

- **Automatic detection:** If `MOTHERDUCK_TOKEN` is set, uses cloud; otherwise uses local
- **Hybrid execution:** Can query local AND cloud data simultaneously
- **Zero code changes:** All CLI commands work identically
- **Bidirectional sync:** Changes sync automatically between devices
- **Backup:** Your 867 runs are safely backed up in cloud

### Multi-Device Workflow

```bash
# On your Mac
export MOTHERDUCK_TOKEN="..."
./run-analysis import workout.gpx  # Syncs to cloud

# On your iPad/iPhone
export MOTHERDUCK_TOKEN="..."
./run-analysis latest  # Sees the same data!
```

### Privacy & Security

- Data encrypted in transit and at rest
- Private by default (not shared)
- Can share specific databases with coach/friends
- GDPR/SOC2 compliant

## Migrating Existing Data

If you have existing `user_profile.json` or `training_plan.json` files, migrate them to the database:

```bash
source .venv/bin/activate
python3 scripts/migrate_json_to_db.py
```

This one-time migration will:
1. Read your JSON files
2. Convert to database format
3. Insert into DuckDB (local or cloud)
4. Verify successful migration

After migration, the JSON files can be backed up or deleted - all data now lives in the database.

## Status

✅ Fully functional with:
- GPX parsing (tested on 867 historical runs)
- FIT parsing (ready for HR data)
- Analysis engine with training science
- **Training plan management with context-aware analysis**
- **VO2 max trend tracking and race predictions**
- **Historical data analysis for intelligent recommendations**
- **MotherDuck cloud sync for multi-device access**
- **User profile & training plan database persistence**
- Report generation with strategic insights
- CLI tool for all operations
- DuckDB storage (local or cloud)

Ready for production use!
