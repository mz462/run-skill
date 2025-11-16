"""
Training Plan Manager

Manages training plans including:
- Plan creation and editing
- Phase tracking (base, build, peak, taper, recovery)
- Weekly structure and key workouts
- Progress monitoring
- Integration with historical data for recommendations

Now uses DuckDB database instead of JSON files for cloud sync support.
"""

import json
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

# Import database manager
sys.path.insert(0, str(Path(__file__).parent))
from db_manager import RunDatabaseManager


@dataclass
class TrainingPhase:
    """Represents a training phase"""
    name: str  # 'base', 'build', 'peak', 'taper', 'recovery'
    start_date: str  # ISO format
    end_date: str
    weekly_volume_km: float
    long_run_km: float
    key_workouts: List[str]  # e.g., ['tempo', 'intervals', 'long']
    focus: str  # Description of phase focus


@dataclass
class TrainingPlan:
    """Represents a complete training plan"""
    name: str
    goal_race: str  # e.g., "Chicago Marathon 2025"
    goal_distance_km: float
    goal_time: Optional[str]  # e.g., "3:30:00"
    goal_date: str  # ISO format
    created_date: str
    phases: List[Dict[str, Any]]  # List of TrainingPhase dicts
    notes: Optional[str] = None


class TrainingPlanManager:
    """Manages training plans and provides context for analysis"""

    def __init__(self, db_manager: Optional[RunDatabaseManager] = None):
        """
        Initialize training plan manager

        Args:
            db_manager: Optional database manager instance (creates new if None)
        """
        self.db = db_manager if db_manager else RunDatabaseManager()
        self._owns_db = db_manager is None  # Track if we created the DB connection
        self.plan = self._load_plan()

    def _load_plan(self) -> Optional[TrainingPlan]:
        """Load active training plan from database"""
        plan_data = self.db.get_active_training_plan()

        if not plan_data:
            return None

        # Convert database format to TrainingPlan dataclass
        try:
            # Parse goal_time from seconds to string format
            goal_time_seconds = plan_data.get('goal_time_seconds')
            if goal_time_seconds:
                hours = goal_time_seconds // 3600
                minutes = (goal_time_seconds % 3600) // 60
                seconds = goal_time_seconds % 60
                goal_time = f"{hours}:{minutes:02d}:{seconds:02d}"
            else:
                goal_time = None

            # Convert phases - parse key_workouts from JSON
            phases = []
            for phase in plan_data.get('phases', []):
                # Parse key_workouts from JSON string if needed
                key_workouts = phase.get('key_workouts', [])
                if isinstance(key_workouts, str):
                    key_workouts = json.loads(key_workouts)

                phases.append({
                    'name': phase['phase_name'],
                    'start_date': str(phase['start_date']),
                    'end_date': str(phase['end_date']),
                    'weekly_volume_km': phase['weekly_volume_km'],
                    'long_run_km': phase['long_run_km'],
                    'key_workouts': key_workouts,
                    'focus': phase['focus']
                })

            return TrainingPlan(
                name=plan_data['name'],
                goal_race=plan_data['goal_race'],
                goal_distance_km=plan_data['goal_distance_km'],
                goal_time=goal_time,
                goal_date=str(plan_data['goal_date']),
                created_date=str(plan_data.get('created_at', datetime.now().isoformat())),
                phases=phases,
                notes=plan_data.get('notes')
            )

        except Exception as e:
            print(f"Error loading training plan: {e}")
            return None

    def _save_plan(self):
        """Save training plan to database"""
        if not self.plan:
            return

        # Convert goal_time string to seconds
        goal_time_seconds = None
        if self.plan.goal_time:
            parts = self.plan.goal_time.split(':')
            if len(parts) == 3:
                hours, minutes, seconds = map(int, parts)
                goal_time_seconds = hours * 3600 + minutes * 60 + seconds

        # Get start/end dates from phases
        start_date = self.plan.phases[0]['start_date'] if self.plan.phases else None
        end_date = self.plan.phases[-1]['end_date'] if self.plan.phases else None

        # Prepare plan data for database
        plan_data = {
            'name': self.plan.name,
            'goal_race': self.plan.goal_race,
            'goal_distance_km': self.plan.goal_distance_km,
            'goal_time_seconds': goal_time_seconds,
            'goal_date': self.plan.goal_date,
            'start_date': start_date,
            'end_date': end_date,
            'notes': self.plan.notes,
            'is_active': True,
            'phases': []
        }

        # Convert phases to database format
        for phase in self.plan.phases:
            plan_data['phases'].append({
                'phase_name': phase['name'],
                'start_date': phase['start_date'],
                'end_date': phase['end_date'],
                'weekly_volume_km': phase['weekly_volume_km'],
                'long_run_km': phase['long_run_km'],
                'key_workouts': phase['key_workouts'],
                'focus': phase['focus']
            })

        # Insert into database
        self.db.insert_training_plan(plan_data)

    def create_plan(
        self,
        name: str,
        goal_race: str,
        goal_distance_km: float,
        goal_date: str,
        goal_time: Optional[str] = None,
        notes: Optional[str] = None
    ) -> TrainingPlan:
        """
        Create a new training plan

        Args:
            name: Plan name
            goal_race: Target race name
            goal_distance_km: Race distance
            goal_date: Race date (ISO format)
            goal_time: Target finish time (optional)
            notes: Additional notes

        Returns:
            New TrainingPlan object
        """
        self.plan = TrainingPlan(
            name=name,
            goal_race=goal_race,
            goal_distance_km=goal_distance_km,
            goal_time=goal_time,
            goal_date=goal_date,
            created_date=datetime.now().isoformat(),
            phases=[],
            notes=notes
        )
        self._save_plan()
        return self.plan

    def add_phase(
        self,
        name: str,
        start_date: str,
        end_date: str,
        weekly_volume_km: float,
        long_run_km: float,
        key_workouts: List[str],
        focus: str
    ):
        """
        Add a training phase to the plan

        Args:
            name: Phase name ('base', 'build', 'peak', 'taper', 'recovery')
            start_date: Start date (ISO format)
            end_date: End date (ISO format)
            weekly_volume_km: Target weekly volume
            long_run_km: Target long run distance
            key_workouts: List of key workout types
            focus: Phase focus description
        """
        if not self.plan:
            raise ValueError("No training plan exists. Create one first.")

        phase = TrainingPhase(
            name=name,
            start_date=start_date,
            end_date=end_date,
            weekly_volume_km=weekly_volume_km,
            long_run_km=long_run_km,
            key_workouts=key_workouts,
            focus=focus
        )

        self.plan.phases.append(asdict(phase))
        self._save_plan()

    def get_current_phase(self) -> Optional[Dict[str, Any]]:
        """
        Get the current training phase based on today's date

        Returns:
            Current phase dictionary or None
        """
        if not self.plan or not self.plan.phases:
            return None

        today = datetime.now().date()

        for phase in self.plan.phases:
            start = datetime.fromisoformat(phase['start_date']).date()
            end = datetime.fromisoformat(phase['end_date']).date()

            if start <= today <= end:
                return phase

        return None

    def get_phase_progress(self) -> Optional[Dict[str, Any]]:
        """
        Get progress information for current phase

        Returns:
            Dictionary with phase progress info
        """
        current_phase = self.get_current_phase()
        if not current_phase:
            return None

        today = datetime.now().date()
        start = datetime.fromisoformat(current_phase['start_date']).date()
        end = datetime.fromisoformat(current_phase['end_date']).date()

        total_days = (end - start).days + 1
        days_completed = (today - start).days + 1
        days_remaining = (end - today).days

        # Calculate which week of the phase we're in
        week_number = (days_completed - 1) // 7 + 1
        total_weeks = (total_days - 1) // 7 + 1

        return {
            'phase_name': current_phase['name'],
            'week_number': week_number,
            'total_weeks': total_weeks,
            'days_completed': days_completed,
            'days_remaining': days_remaining,
            'total_days': total_days,
            'progress_pct': round((days_completed / total_days) * 100, 1),
            'start_date': current_phase['start_date'],
            'end_date': current_phase['end_date'],
            'weekly_volume_target_km': current_phase['weekly_volume_km'],
            'long_run_target_km': current_phase['long_run_km'],
            'key_workouts': current_phase['key_workouts'],
            'focus': current_phase['focus']
        }

    def get_race_countdown(self) -> Optional[Dict[str, Any]]:
        """
        Get countdown information to goal race

        Returns:
            Dictionary with race countdown info
        """
        if not self.plan:
            return None

        today = datetime.now().date()
        race_date = datetime.fromisoformat(self.plan.goal_date).date()
        days_until = (race_date - today).days

        weeks_until = days_until // 7

        return {
            'goal_race': self.plan.goal_race,
            'race_date': self.plan.goal_date,
            'days_until_race': days_until,
            'weeks_until_race': weeks_until,
            'goal_distance_km': self.plan.goal_distance_km,
            'goal_time': self.plan.goal_time,
            'is_past': days_until < 0
        }

    def get_plan_summary(self) -> Optional[Dict[str, Any]]:
        """
        Get complete plan summary including current status

        Returns:
            Dictionary with full plan context
        """
        if not self.plan:
            return None

        current_phase = self.get_current_phase()
        phase_progress = self.get_phase_progress()
        race_countdown = self.get_race_countdown()

        return {
            'plan_name': self.plan.name,
            'goal_race': self.plan.goal_race,
            'goal_distance_km': self.plan.goal_distance_km,
            'goal_time': self.plan.goal_time,
            'goal_date': self.plan.goal_date,
            'current_phase': current_phase,
            'phase_progress': phase_progress,
            'race_countdown': race_countdown,
            'total_phases': len(self.plan.phases),
            'notes': self.plan.notes
        }

    def update_phase(self, phase_index: int, updates: Dict[str, Any]):
        """
        Update an existing phase

        Args:
            phase_index: Index of phase to update
            updates: Dictionary of fields to update
        """
        if not self.plan or phase_index >= len(self.plan.phases):
            raise ValueError("Invalid phase index")

        self.plan.phases[phase_index].update(updates)
        self._save_plan()

    def delete_plan(self):
        """Delete the current training plan"""
        if self.plan_path.exists():
            self.plan_path.unlink()
        self.plan = None

    def has_plan(self) -> bool:
        """Check if a training plan exists"""
        return self.plan is not None

    def close(self):
        """Close database connection if we own it"""
        if self._owns_db and self.db:
            self.db.close()


def create_interactive_plan():
    """Interactive CLI for creating a training plan"""
    print("=" * 60)
    print("CREATE TRAINING PLAN")
    print("=" * 60)

    manager = TrainingPlanManager()

    if manager.has_plan():
        print(f"\nExisting plan found: {manager.plan.name}")
        overwrite = input("Overwrite? (y/n): ").lower()
        if overwrite != 'y':
            print("Keeping existing plan.")
            return

    # Get plan details
    print("\n--- Plan Details ---")
    name = input("Plan name (e.g., 'Spring Marathon 2025'): ")
    goal_race = input("Goal race (e.g., 'Chicago Marathon'): ")

    print("\nRace distance:")
    print("  1. 5K (5 km)")
    print("  2. 10K (10 km)")
    print("  3. Half Marathon (21.1 km)")
    print("  4. Marathon (42.2 km)")
    print("  5. Custom")
    distance_choice = input("Select (1-5): ")

    distance_map = {'1': 5.0, '2': 10.0, '3': 21.1, '4': 42.2}
    if distance_choice in distance_map:
        goal_distance = distance_map[distance_choice]
    else:
        goal_distance = float(input("Enter distance in km: "))

    goal_date = input("Race date (YYYY-MM-DD): ")
    goal_time = input("Goal time (HH:MM:SS, or press enter to skip): ").strip() or None
    notes = input("Plan notes (optional): ").strip() or None

    # Create plan
    plan = manager.create_plan(
        name=name,
        goal_race=goal_race,
        goal_distance_km=goal_distance,
        goal_date=goal_date,
        goal_time=goal_time,
        notes=notes
    )

    print(f"\n✓ Training plan '{name}' created!")

    # Ask about phases
    print("\n--- Add Training Phases ---")
    add_phases = input("Add phases now? (y/n): ").lower()

    if add_phases == 'y':
        while True:
            print("\n--- New Phase ---")
            phase_name = input("Phase name (base/build/peak/taper/recovery): ")
            start_date = input("Start date (YYYY-MM-DD): ")
            end_date = input("End date (YYYY-MM-DD): ")
            weekly_volume = float(input("Weekly volume target (km): "))
            long_run = float(input("Long run target (km): "))

            print("Key workouts (comma-separated, e.g., 'tempo,intervals,long'): ")
            key_workouts = [w.strip() for w in input().split(',')]

            focus = input("Phase focus/goal: ")

            manager.add_phase(
                name=phase_name,
                start_date=start_date,
                end_date=end_date,
                weekly_volume_km=weekly_volume,
                long_run_km=long_run,
                key_workouts=key_workouts,
                focus=focus
            )

            print(f"✓ Phase '{phase_name}' added!")

            more = input("\nAdd another phase? (y/n): ").lower()
            if more != 'y':
                break

    print("\n" + "=" * 60)
    print("TRAINING PLAN CREATED")
    print("=" * 60)
    print(f"Goal: {plan.goal_race} on {plan.goal_date}")
    print(f"Phases: {len(plan.phases)}")
    print("\nUse './run-analysis plan status' to see current status")


if __name__ == "__main__":
    # Test or run interactive creation
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == 'create':
        create_interactive_plan()
    else:
        # Show example usage
        print("Training Plan Manager")
        print("\nUsage:")
        print("  python training_plan_manager.py create")
        print("\nOr import as module:")
        print("  from training_plan_manager import TrainingPlanManager")
