"""
Migrate user_profile.json and training_plan.json to DuckDB tables

This is a one-time migration script to move data from JSON files into the database
for cloud sync support via MotherDuck.
"""

import json
import sys
from pathlib import Path
from datetime import datetime

# Add scripts directory to path
sys.path.insert(0, str(Path(__file__).parent))

from db_manager import RunDatabaseManager


def parse_time_string(time_str: str) -> int:
    """Convert time string like '1:30:00' to seconds"""
    if not time_str:
        return None

    parts = time_str.split(':')
    if len(parts) == 3:  # HH:MM:SS
        hours, minutes, seconds = map(int, parts)
        return hours * 3600 + minutes * 60 + seconds
    elif len(parts) == 2:  # MM:SS
        minutes, seconds = map(int, parts)
        return minutes * 60 + seconds
    else:
        return int(time_str)


def migrate_user_profile(db: RunDatabaseManager, json_path: str):
    """Migrate user_profile.json to database"""

    if not Path(json_path).exists():
        print(f"⚠️  No user profile found at {json_path}")
        return

    print("\n" + "=" * 60)
    print("MIGRATING USER PROFILE")
    print("=" * 60)

    with open(json_path, 'r') as f:
        profile_json = json.load(f)

    # Flatten the nested structure
    profile_data = {
        'name': profile_json.get('name', 'Runner'),

        # Units
        'pace_unit': profile_json.get('units', {}).get('pace', 'min_per_km'),
        'distance_unit': profile_json.get('units', {}).get('distance', 'km'),
        'temperature_unit': profile_json.get('units', {}).get('temperature', 'fahrenheit'),

        # Physiology
        'max_hr': profile_json.get('physiology', {}).get('max_hr'),
        'resting_hr': profile_json.get('physiology', {}).get('resting_hr'),
        'vo2max_current': profile_json.get('physiology', {}).get('vo2max_current'),
        'vo2max_peak': profile_json.get('physiology', {}).get('vo2max_peak'),
        'weight_kg': profile_json.get('physiology', {}).get('weight_kg'),

        # Training
        'current_phase': profile_json.get('training', {}).get('current_phase', 'base'),
        'weekly_volume_target_km': profile_json.get('training', {}).get('weekly_volume_target_km'),
        'long_run_target_km': profile_json.get('training', {}).get('long_run_target_km'),
        'race_goal': profile_json.get('training', {}).get('race_goal'),

        # Personal records (convert time strings to seconds)
        'pr_5k_seconds': parse_time_string(profile_json.get('personal_records', {}).get('5k')),
        'pr_10k_seconds': parse_time_string(profile_json.get('personal_records', {}).get('10k')),
        'pr_half_marathon_seconds': parse_time_string(profile_json.get('personal_records', {}).get('half_marathon')),
        'pr_marathon_seconds': parse_time_string(profile_json.get('personal_records', {}).get('marathon')),

        # Preferences
        'auto_detect_run_type': profile_json.get('preferences', {}).get('auto_detect_run_type', True),
        'include_walk_breaks': profile_json.get('preferences', {}).get('include_walk_breaks', True),
        'min_distance_km': profile_json.get('preferences', {}).get('min_distance_km', 1.0),
    }

    # Remove None values for cleaner database
    profile_data = {k: v for k, v in profile_data.items() if v is not None}

    print(f"\nProfile data to migrate:")
    for key, value in profile_data.items():
        print(f"  {key}: {value}")

    # Insert/update profile
    db.upsert_user_profile(profile_data)

    print(f"\n✓ User profile migrated successfully!")

    # Verify
    saved_profile = db.get_user_profile()
    print(f"\nVerification - Profile in database:")
    print(f"  Name: {saved_profile['name']}")
    print(f"  Units: {saved_profile['pace_unit']}, {saved_profile['distance_unit']}")
    print(f"  PRs: 5K={saved_profile['pr_5k_seconds']}s, 10K={saved_profile['pr_10k_seconds']}s")


def migrate_training_plan(db: RunDatabaseManager, json_path: str):
    """Migrate training_plan.json to database"""

    if not Path(json_path).exists():
        print(f"\n⚠️  No training plan found at {json_path}")
        return

    print("\n" + "=" * 60)
    print("MIGRATING TRAINING PLAN")
    print("=" * 60)

    with open(json_path, 'r') as f:
        plan_json = json.load(f)

    # Parse plan data
    plan_data = {
        'name': plan_json.get('name'),
        'goal_race': plan_json.get('goal_race'),
        'goal_distance_km': plan_json.get('goal_distance_km'),
        'goal_time_seconds': parse_time_string(plan_json.get('goal_time')),
        'goal_date': plan_json.get('goal_date'),
        'notes': plan_json.get('notes'),
        'is_active': True,
    }

    # Get start and end dates from phases
    phases = plan_json.get('phases', [])
    if phases:
        plan_data['start_date'] = phases[0]['start_date']
        plan_data['end_date'] = phases[-1]['end_date']

    print(f"\nPlan: {plan_data['name']}")
    print(f"Goal: {plan_data['goal_race']} on {plan_data['goal_date']}")
    print(f"Target time: {plan_data['goal_time_seconds']}s")
    print(f"Phases: {len(phases)}")

    # Add phases
    plan_data['phases'] = []
    for phase in phases:
        phase_data = {
            'phase_name': phase['name'],
            'start_date': phase['start_date'],
            'end_date': phase['end_date'],
            'weekly_volume_km': phase.get('weekly_volume_km'),
            'long_run_km': phase.get('long_run_km'),
            'key_workouts': phase.get('key_workouts', []),
            'focus': phase.get('focus'),
        }
        plan_data['phases'].append(phase_data)
        print(f"  - {phase['name']}: {phase['start_date']} to {phase['end_date']}")

    # Insert plan
    plan_id = db.insert_training_plan(plan_data)

    if plan_id:
        print(f"\n✓ Training plan migrated successfully (ID: {plan_id})!")

        # Verify
        saved_plan = db.get_active_training_plan()
        print(f"\nVerification - Plan in database:")
        print(f"  ID: {saved_plan['id']}")
        print(f"  Name: {saved_plan['name']}")
        print(f"  Active: {saved_plan['is_active']}")
        print(f"  Phases: {len(saved_plan['phases'])}")
    else:
        print(f"\n✗ Failed to migrate training plan")


def main():
    """Run migration"""
    print("\n" + "=" * 60)
    print("JSON TO DATABASE MIGRATION")
    print("=" * 60)
    print("\nThis script migrates user_profile.json and training_plan.json")
    print("to the DuckDB database for cloud sync support.")
    print("=" * 60)

    # Initialize database connection
    db = RunDatabaseManager()

    print(f"\nDatabase: {'MotherDuck (cloud)' if db.is_motherduck else 'Local'}")

    # Migrate user profile
    profile_path = Path(__file__).parent.parent / "data" / "user_profile.json"
    migrate_user_profile(db, str(profile_path))

    # Migrate training plan
    plan_path = Path(__file__).parent.parent / "data" / "training_plan.json"
    migrate_training_plan(db, str(plan_path))

    # Close database
    db.close()

    print("\n" + "=" * 60)
    print("MIGRATION COMPLETE!")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Verify data is in database by running:")
    print("   ./run-analysis profile")
    print("   ./run-analysis plan status")
    print("\n2. (Optional) Backup JSON files:")
    print("   mv data/user_profile.json data/user_profile.json.backup")
    print("   mv data/training_plan.json data/training_plan.json.backup")
    print("\n3. (Optional) If using MotherDuck, verify cloud sync:")
    print("   Check https://app.motherduck.com/")
    print()


if __name__ == "__main__":
    main()
