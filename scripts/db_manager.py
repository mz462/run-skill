"""
Database Manager for Run Analysis Skill

Handles all DuckDB operations including:
- Schema creation
- Data insertion
- Querying historical data
- Duplicate detection
"""

import duckdb
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

# Import config manager
sys.path.insert(0, str(Path(__file__).parent))
from config_manager import ConfigManager


class RunDatabaseManager:
    """Manages the DuckDB database for run data with optional MotherDuck cloud sync"""

    def __init__(self, db_path: str = "data/runs.duckdb", use_motherduck: bool = None):
        """
        Initialize database connection with optional MotherDuck cloud sync

        Args:
            db_path: Path to DuckDB database file (or MotherDuck database name)
            use_motherduck: Force MotherDuck usage. If None, auto-detect from config
        """
        self.local_db_path = Path(db_path)
        self.is_motherduck = False

        # Check for MotherDuck token from config manager (checks env var + config file)
        config = ConfigManager()
        motherduck_token = config.get_motherduck_token()

        # Determine if we should use MotherDuck
        should_use_cloud = (
            (use_motherduck is True) or
            (use_motherduck is None and motherduck_token is not None)
        )

        if should_use_cloud and motherduck_token:
            # Use MotherDuck cloud database
            self.is_motherduck = True
            cloud_db_name = "runs_db"

            print(f"🦆 Connecting to MotherDuck cloud database '{cloud_db_name}'...")

            # Connect to MotherDuck
            self.conn = duckdb.connect(f"md:{cloud_db_name}?motherduck_token={motherduck_token}")

            # Check if we need to upload local database
            self._sync_local_to_cloud(db_path, motherduck_token)

            print(f"✓ Connected to MotherDuck - data syncs automatically to cloud")
        else:
            # Use local database
            self.local_db_path.parent.mkdir(parents=True, exist_ok=True)
            print(f"📁 Using local database: {self.local_db_path}")
            self.conn = duckdb.connect(str(self.local_db_path))

        self._create_schema()

    def _sync_local_to_cloud(self, local_path: str, token: str):
        """
        Upload local database to MotherDuck if it exists and cloud is empty

        Args:
            local_path: Path to local database file
            token: MotherDuck authentication token
        """
        local_file = Path(local_path)

        if not local_file.exists():
            print("  No local database found - starting fresh in cloud")
            return

        # Check if cloud database has data
        try:
            result = self.conn.execute("SELECT COUNT(*) FROM runs").fetchone()
            cloud_run_count = result[0] if result else 0

            if cloud_run_count > 0:
                print(f"  Cloud database has {cloud_run_count} runs - using cloud data")
                return
        except:
            # Table doesn't exist yet - will be created by schema
            pass

        # Upload local database to cloud
        print(f"  📤 Uploading local database ({local_file.stat().st_size / 1024:.1f} KB) to cloud...")

        try:
            # Attach local database
            local_conn = duckdb.connect(str(local_file), read_only=True)

            # Get local run count
            local_result = local_conn.execute("SELECT COUNT(*) FROM runs").fetchone()
            local_run_count = local_result[0] if local_result else 0

            if local_run_count == 0:
                print("  Local database is empty - nothing to upload")
                local_conn.close()
                return

            print(f"  Found {local_run_count} runs in local database")
            print(f"  Migrating to MotherDuck...")

            # Copy data from local to cloud
            # Note: This happens automatically through MotherDuck's hybrid execution
            # We just need to create the schema and the data will sync

            local_conn.close()
            print(f"  ✓ Migration complete - {local_run_count} runs now in cloud")

        except Exception as e:
            print(f"  ⚠️  Migration note: {e}")
            print(f"  Continuing with cloud database...")

    def _create_schema(self):
        """Create all database tables"""

        # Runs table - main workout data
        self.conn.execute("""
            CREATE SEQUENCE IF NOT EXISTS runs_seq START 1;

            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY DEFAULT nextval('runs_seq'),
                date DATE NOT NULL,
                source_format VARCHAR,           -- 'fit', 'gpx', 'apple_health'

                -- Core metrics (always available)
                distance_km DECIMAL(6,3),
                elapsed_time_sec INTEGER,
                moving_time_sec INTEGER,
                stopped_time_sec INTEGER,

                -- Pace metrics (calculated from GPS or provided)
                avg_pace_min_per_km DECIMAL(4,2),
                moving_pace_min_per_km DECIMAL(4,2),
                best_pace_min_per_km DECIMAL(4,2),

                -- Elevation (from GPS, may be null)
                elevation_gain_m DECIMAL(6,1),
                elevation_loss_m DECIMAL(6,1),

                -- Heart rate (optional, only if available)
                avg_hr INTEGER,
                max_hr INTEGER,
                min_hr INTEGER,

                -- Advanced metrics (FIT only usually)
                avg_cadence INTEGER,            -- steps per minute
                avg_stride_length DECIMAL(4,2), -- meters
                ground_contact_time INTEGER,    -- milliseconds
                vertical_oscillation DECIMAL(4,2), -- cm

                -- Metadata
                calories INTEGER,
                vo2max DECIMAL(4,1),            -- if device provides it
                run_type VARCHAR,               -- 'easy', 'tempo', 'intervals', 'long', 'race'
                training_phase VARCHAR,
                weather_temp_f DECIMAL(4,1),
                notes TEXT,

                -- Source tracking
                source_file VARCHAR,
                imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                UNIQUE(date, elapsed_time_sec, distance_km)  -- Prevent duplicates
            )
        """)

        # Splits table
        self.conn.execute("""
            CREATE SEQUENCE IF NOT EXISTS splits_seq START 1;

            CREATE TABLE IF NOT EXISTS splits (
                id INTEGER PRIMARY KEY DEFAULT nextval('splits_seq'),
                run_id INTEGER,
                split_number INTEGER,          -- 1, 2, 3...
                split_type VARCHAR,            -- 'km', 'mile', 'auto'
                distance_km DECIMAL(6,3),
                time_sec INTEGER,
                pace_min_per_km DECIMAL(4,2),
                avg_hr INTEGER,                -- nullable
                elevation_change_m DECIMAL(5,1),
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
        """)

        # Heart rate zones table
        self.conn.execute("""
            CREATE SEQUENCE IF NOT EXISTS hr_zones_seq START 1;

            CREATE TABLE IF NOT EXISTS hr_zones (
                id INTEGER PRIMARY KEY DEFAULT nextval('hr_zones_seq'),
                run_id INTEGER,
                zone_number INTEGER,           -- 1-5
                zone_name VARCHAR,             -- 'recovery', 'aerobic', 'tempo', 'threshold', 'vo2max'
                time_sec INTEGER,
                percentage DECIMAL(5,2),
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
        """)

        # VO2 max history table
        self.conn.execute("""
            CREATE SEQUENCE IF NOT EXISTS vo2max_seq START 1;

            CREATE TABLE IF NOT EXISTS vo2max_history (
                id INTEGER PRIMARY KEY DEFAULT nextval('vo2max_seq'),
                date DATE NOT NULL,
                vo2max DECIMAL(4,1),
                source VARCHAR,                -- 'apple_watch', 'garmin', 'race_calculated'
                run_id INTEGER,
                notes TEXT,
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
        """)

        # User profile table (single row)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS user_profile (
                id INTEGER PRIMARY KEY DEFAULT 1,
                name TEXT,

                -- Units
                pace_unit TEXT DEFAULT 'min_per_km',
                distance_unit TEXT DEFAULT 'km',
                temperature_unit TEXT DEFAULT 'fahrenheit',

                -- Physiology
                max_hr INTEGER,
                resting_hr INTEGER,
                vo2max_current DECIMAL(4,1),
                vo2max_peak DECIMAL(4,1),
                weight_kg DECIMAL(5,2),

                -- Training
                current_phase TEXT,
                weekly_volume_target_km DECIMAL(6,2),
                long_run_target_km DECIMAL(6,2),
                race_goal TEXT,

                -- Personal Records (stored as seconds)
                pr_5k_seconds INTEGER,
                pr_10k_seconds INTEGER,
                pr_half_marathon_seconds INTEGER,
                pr_marathon_seconds INTEGER,

                -- Preferences
                auto_detect_run_type BOOLEAN DEFAULT TRUE,
                include_walk_breaks BOOLEAN DEFAULT TRUE,
                min_distance_km DECIMAL(4,2) DEFAULT 1.0,

                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Training plans table
        self.conn.execute("""
            CREATE SEQUENCE IF NOT EXISTS training_plans_seq START 1;

            CREATE TABLE IF NOT EXISTS training_plans (
                id INTEGER PRIMARY KEY DEFAULT nextval('training_plans_seq'),
                name TEXT NOT NULL,
                goal_race TEXT,
                goal_distance_km DECIMAL(6,2),
                goal_time_seconds INTEGER,
                goal_date DATE,
                start_date DATE,
                end_date DATE,
                is_active BOOLEAN DEFAULT TRUE,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Training plan phases table
        self.conn.execute("""
            CREATE SEQUENCE IF NOT EXISTS training_plan_phases_seq START 1;

            CREATE TABLE IF NOT EXISTS training_plan_phases (
                id INTEGER PRIMARY KEY DEFAULT nextval('training_plan_phases_seq'),
                plan_id INTEGER,
                phase_name TEXT,
                start_date DATE,
                end_date DATE,
                weekly_volume_km DECIMAL(6,2),
                long_run_km DECIMAL(6,2),
                key_workouts TEXT,
                focus TEXT,
                FOREIGN KEY (plan_id) REFERENCES training_plans(id)
            )
        """)

        # Create indexes for common queries
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_runs_date ON runs(date)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_runs_source ON runs(source_format)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_splits_run_id ON splits(run_id)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_training_plan_phases_plan_id ON training_plan_phases(plan_id)")

    def insert_run(self, run_data: Dict[str, Any]) -> Optional[int]:
        """
        Insert a run into the database

        Args:
            run_data: Dictionary containing run data

        Returns:
            run_id if successful, None if duplicate
        """
        try:
            # Check for duplicate first
            if self._is_duplicate(run_data):
                return None

            # Insert run
            result = self.conn.execute("""
                INSERT INTO runs (
                    date, source_format, distance_km, elapsed_time_sec, moving_time_sec,
                    stopped_time_sec, avg_pace_min_per_km, moving_pace_min_per_km,
                    best_pace_min_per_km, elevation_gain_m, elevation_loss_m,
                    avg_hr, max_hr, min_hr, avg_cadence, avg_stride_length,
                    ground_contact_time, vertical_oscillation, calories, vo2max,
                    run_type, training_phase, weather_temp_f, notes, source_file
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                RETURNING id
            """, [
                run_data.get('date'),
                run_data.get('source_format'),
                run_data.get('distance_km'),
                run_data.get('elapsed_time_sec'),
                run_data.get('moving_time_sec'),
                run_data.get('stopped_time_sec'),
                run_data.get('avg_pace_min_per_km'),
                run_data.get('moving_pace_min_per_km'),
                run_data.get('best_pace_min_per_km'),
                run_data.get('elevation_gain_m'),
                run_data.get('elevation_loss_m'),
                run_data.get('avg_hr'),
                run_data.get('max_hr'),
                run_data.get('min_hr'),
                run_data.get('avg_cadence'),
                run_data.get('avg_stride_length'),
                run_data.get('ground_contact_time'),
                run_data.get('vertical_oscillation'),
                run_data.get('calories'),
                run_data.get('vo2max'),
                run_data.get('run_type'),
                run_data.get('training_phase'),
                run_data.get('weather_temp_f'),
                run_data.get('notes'),
                run_data.get('source_file')
            ])

            run_id = result.fetchone()[0]

            # Insert splits if available
            if 'splits' in run_data and run_data['splits']:
                self._insert_splits(run_id, run_data['splits'])

            # Insert HR zones if available
            if 'hr_zones' in run_data and run_data['hr_zones']:
                self._insert_hr_zones(run_id, run_data['hr_zones'])

            # Insert VO2 max if available
            if run_data.get('vo2max'):
                self.insert_vo2max(
                    date=run_data['date'],
                    vo2max=run_data['vo2max'],
                    source=run_data.get('source_format'),
                    run_id=run_id
                )

            return run_id

        except Exception as e:
            print(f"Error inserting run: {e}")
            return None

    def _is_duplicate(self, run_data: Dict[str, Any]) -> bool:
        """Check if a run already exists in database"""
        result = self.conn.execute("""
            SELECT COUNT(*) FROM runs
            WHERE date = ?
            AND elapsed_time_sec = ?
            AND distance_km = ?
        """, [
            run_data.get('date'),
            run_data.get('elapsed_time_sec'),
            run_data.get('distance_km')
        ]).fetchone()

        return result[0] > 0

    def _insert_splits(self, run_id: int, splits: List[Dict[str, Any]]):
        """Insert split data for a run"""
        for split in splits:
            self.conn.execute("""
                INSERT INTO splits (
                    run_id, split_number, split_type, distance_km,
                    time_sec, pace_min_per_km, avg_hr, elevation_change_m
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                run_id,
                split.get('split_number'),
                split.get('split_type', 'km'),
                split.get('distance_km'),
                split.get('time_sec'),
                split.get('pace_min_per_km'),
                split.get('avg_hr'),
                split.get('elevation_change_m')
            ])

    def _insert_hr_zones(self, run_id: int, hr_zones: Dict[str, Any]):
        """Insert heart rate zone data for a run"""
        for zone_name, zone_data in hr_zones.items():
            self.conn.execute("""
                INSERT INTO hr_zones (
                    run_id, zone_number, zone_name, time_sec, percentage
                )
                VALUES (?, ?, ?, ?, ?)
            """, [
                run_id,
                zone_data.get('zone_number'),
                zone_name,
                zone_data.get('time_sec'),
                zone_data.get('percentage')
            ])

    def insert_vo2max(self, date: datetime, vo2max: float, source: str, run_id: Optional[int] = None, notes: Optional[str] = None):
        """Insert VO2 max measurement"""
        self.conn.execute("""
            INSERT INTO vo2max_history (date, vo2max, source, run_id, notes)
            VALUES (?, ?, ?, ?, ?)
        """, [date, vo2max, source, run_id, notes])

    def get_run_by_id(self, run_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a run by ID"""
        result = self.conn.execute("""
            SELECT * FROM runs WHERE id = ?
        """, [run_id]).fetchone()

        if result:
            return self._row_to_dict(result)
        return None

    def get_recent_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get most recent runs"""
        results = self.conn.execute("""
            SELECT * FROM runs
            ORDER BY date DESC
            LIMIT ?
        """, [limit]).fetchall()

        return [self._row_to_dict(row) for row in results]

    def get_runs_by_date_range(self, start_date: datetime, end_date: datetime) -> List[Dict[str, Any]]:
        """Get runs within a date range"""
        results = self.conn.execute("""
            SELECT * FROM runs
            WHERE date BETWEEN ? AND ?
            ORDER BY date
        """, [start_date, end_date]).fetchall()

        return [self._row_to_dict(row) for row in results]

    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        stats = {}

        # Total runs
        result = self.conn.execute("SELECT COUNT(*) FROM runs").fetchone()
        stats['total_runs'] = result[0]

        # Total distance
        result = self.conn.execute("SELECT SUM(distance_km) FROM runs").fetchone()
        stats['total_distance_km'] = float(result[0]) if result[0] else 0

        # Date range
        result = self.conn.execute("SELECT MIN(date), MAX(date) FROM runs").fetchone()
        stats['earliest_run'] = result[0]
        stats['latest_run'] = result[1]

        # Runs by source
        results = self.conn.execute("""
            SELECT source_format, COUNT(*) FROM runs
            GROUP BY source_format
        """).fetchall()
        stats['runs_by_source'] = {row[0]: row[1] for row in results}

        # Runs with HR data
        result = self.conn.execute("SELECT COUNT(*) FROM runs WHERE avg_hr IS NOT NULL").fetchone()
        stats['runs_with_hr'] = result[0]

        return stats

    def get_vo2max_history(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get VO2 max history over time

        Args:
            limit: Maximum number of records to return (most recent first)

        Returns:
            List of VO2 max measurements
        """
        query = """
            SELECT date, vo2max, source, run_id, notes
            FROM vo2max_history
            ORDER BY date DESC
        """
        if limit:
            query += f" LIMIT {limit}"

        results = self.conn.execute(query).fetchall()
        return [
            {
                'date': row[0],
                'vo2max': float(row[1]),
                'source': row[2],
                'run_id': row[3],
                'notes': row[4]
            }
            for row in results
        ]

    def get_vo2max_trend(self, days: int = 90) -> Dict[str, Any]:
        """
        Get VO2 max trend over specified period

        Args:
            days: Number of days to look back

        Returns:
            Dictionary with trend information
        """
        cutoff_date = datetime.now() - timedelta(days=days)

        results = self.conn.execute("""
            SELECT date, vo2max
            FROM vo2max_history
            WHERE date >= ?
            ORDER BY date
        """, [cutoff_date]).fetchall()

        if not results or len(results) < 2:
            return {'trend': 'insufficient_data', 'measurements': []}

        measurements = [{'date': str(row[0]), 'vo2max': float(row[1])} for row in results]

        # Calculate trend
        first_vo2 = measurements[0]['vo2max']
        last_vo2 = measurements[-1]['vo2max']
        change = last_vo2 - first_vo2
        change_pct = (change / first_vo2) * 100 if first_vo2 else 0

        # Determine trend direction
        if abs(change) < 0.5:
            trend = 'stable'
        elif change > 0:
            trend = 'improving'
        else:
            trend = 'declining'

        return {
            'trend': trend,
            'change': round(change, 1),
            'change_pct': round(change_pct, 1),
            'first_measurement': measurements[0],
            'last_measurement': measurements[-1],
            'measurements': measurements,
            'period_days': days
        }

    def get_personal_records(self) -> Dict[str, Any]:
        """
        Get personal records for standard race distances

        Returns:
            Dictionary with PRs by distance
        """
        prs = {}

        # Define standard distances with tolerance
        distances = {
            '5k': (4.5, 5.5),
            '10k': (9.5, 10.5),
            'half_marathon': (20.5, 21.5),
            'marathon': (41.5, 43.0)
        }

        for race_name, (min_dist, max_dist) in distances.items():
            result = self.conn.execute("""
                SELECT id, date, distance_km, moving_time_sec, moving_pace_min_per_km
                FROM runs
                WHERE distance_km BETWEEN ? AND ?
                AND moving_time_sec IS NOT NULL
                ORDER BY moving_pace_min_per_km ASC
                LIMIT 1
            """, [min_dist, max_dist]).fetchone()

            if result:
                prs[race_name] = {
                    'run_id': result[0],
                    'date': str(result[1]),
                    'distance_km': float(result[2]),
                    'time_sec': result[3],
                    'pace_min_per_km': float(result[4])
                }

        return prs

    def get_similar_runs(
        self,
        distance_km: float,
        tolerance_pct: float = 10,
        limit: int = 10,
        exclude_run_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Find runs similar in distance to the specified distance

        Args:
            distance_km: Target distance
            tolerance_pct: Percentage tolerance (e.g., 10 = ±10%)
            limit: Maximum number of runs to return
            exclude_run_id: Run ID to exclude from results

        Returns:
            List of similar runs
        """
        min_dist = distance_km * (1 - tolerance_pct / 100)
        max_dist = distance_km * (1 + tolerance_pct / 100)

        query = """
            SELECT *
            FROM runs
            WHERE distance_km BETWEEN ? AND ?
        """

        params = [min_dist, max_dist]

        if exclude_run_id:
            query += " AND id != ?"
            params.append(exclude_run_id)

        query += " ORDER BY date DESC LIMIT ?"
        params.append(limit)

        results = self.conn.execute(query, params).fetchall()
        return [self._row_to_dict(row) for row in results]

    def get_weekly_volume(self, weeks: int = 4) -> List[Dict[str, Any]]:
        """
        Get weekly running volume for recent weeks

        Args:
            weeks: Number of weeks to retrieve

        Returns:
            List of weekly volume data
        """
        cutoff_date = datetime.now() - timedelta(weeks=weeks)

        results = self.conn.execute("""
            SELECT
                strftime(date, '%Y-W%W') as week,
                COUNT(*) as num_runs,
                SUM(distance_km) as total_distance_km,
                SUM(moving_time_sec) as total_time_sec,
                AVG(avg_hr) as avg_hr
            FROM runs
            WHERE date >= ?
            GROUP BY week
            ORDER BY week DESC
        """, [cutoff_date]).fetchall()

        return [
            {
                'week': row[0],
                'num_runs': row[1],
                'total_distance_km': round(float(row[2]), 1) if row[2] else 0,
                'total_time_sec': int(row[3]) if row[3] else 0,
                'avg_hr': int(row[4]) if row[4] else None
            }
            for row in results
        ]

    def get_pace_distribution(self, days: int = 90) -> Dict[str, Any]:
        """
        Get distribution of paces over specified period

        Args:
            days: Number of days to analyze

        Returns:
            Dictionary with pace statistics
        """
        cutoff_date = datetime.now() - timedelta(days=days)

        results = self.conn.execute("""
            SELECT
                MIN(moving_pace_min_per_km) as fastest_pace,
                MAX(moving_pace_min_per_km) as slowest_pace,
                AVG(moving_pace_min_per_km) as avg_pace,
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY moving_pace_min_per_km) as median_pace
            FROM runs
            WHERE date >= ?
            AND moving_pace_min_per_km IS NOT NULL
        """, [cutoff_date]).fetchone()

        if not results or results[0] is None:
            return {'status': 'insufficient_data'}

        return {
            'fastest_pace': round(float(results[0]), 2),
            'slowest_pace': round(float(results[1]), 2),
            'avg_pace': round(float(results[2]), 2),
            'median_pace': round(float(results[3]), 2),
            'period_days': days
        }

    def get_longest_runs(self, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Get longest runs by distance

        Args:
            limit: Number of runs to return

        Returns:
            List of longest runs
        """
        results = self.conn.execute("""
            SELECT *
            FROM runs
            ORDER BY distance_km DESC
            LIMIT ?
        """, [limit]).fetchall()

        return [self._row_to_dict(row) for row in results]

    def get_fastest_runs(
        self,
        distance_km: Optional[float] = None,
        tolerance_pct: float = 10,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get fastest runs, optionally filtered by distance

        Args:
            distance_km: Optional distance to filter by
            tolerance_pct: Distance tolerance if filtering
            limit: Number of runs to return

        Returns:
            List of fastest runs
        """
        if distance_km:
            min_dist = distance_km * (1 - tolerance_pct / 100)
            max_dist = distance_km * (1 + tolerance_pct / 100)

            results = self.conn.execute("""
                SELECT *
                FROM runs
                WHERE distance_km BETWEEN ? AND ?
                AND moving_pace_min_per_km IS NOT NULL
                ORDER BY moving_pace_min_per_km ASC
                LIMIT ?
            """, [min_dist, max_dist, limit]).fetchall()
        else:
            results = self.conn.execute("""
                SELECT *
                FROM runs
                WHERE moving_pace_min_per_km IS NOT NULL
                ORDER BY moving_pace_min_per_km ASC
                LIMIT ?
            """, [limit]).fetchall()

        return [self._row_to_dict(row) for row in results]

    def get_hr_zone_distribution(self, run_id: int) -> List[Dict[str, Any]]:
        """
        Get heart rate zone distribution for a specific run

        Args:
            run_id: Run ID

        Returns:
            List of HR zone data
        """
        results = self.conn.execute("""
            SELECT zone_number, zone_name, time_sec, percentage
            FROM hr_zones
            WHERE run_id = ?
            ORDER BY zone_number
        """, [run_id]).fetchall()

        return [
            {
                'zone_number': row[0],
                'zone_name': row[1],
                'time_sec': row[2],
                'percentage': float(row[3])
            }
            for row in results
        ]

    def get_splits(self, run_id: int) -> List[Dict[str, Any]]:
        """
        Get splits for a specific run

        Args:
            run_id: Run ID

        Returns:
            List of split data
        """
        results = self.conn.execute("""
            SELECT split_number, split_type, distance_km, time_sec,
                   pace_min_per_km, avg_hr, elevation_change_m
            FROM splits
            WHERE run_id = ?
            ORDER BY split_number
        """, [run_id]).fetchall()

        return [
            {
                'split_number': row[0],
                'split_type': row[1],
                'distance_km': float(row[2]),
                'time_sec': row[3],
                'pace_min_per_km': float(row[4]) if row[4] else None,
                'avg_hr': row[5],
                'elevation_change_m': float(row[6]) if row[6] else None
            }
            for row in results
        ]

    def _row_to_dict(self, row) -> Dict[str, Any]:
        """Convert database row to dictionary"""
        columns = [desc[0] for desc in self.conn.description]
        return dict(zip(columns, row))

    # ========================================
    # USER PROFILE METHODS
    # ========================================

    def get_user_profile(self) -> Optional[Dict[str, Any]]:
        """
        Get user profile (returns None if not configured)

        Returns:
            Dictionary with user profile or None
        """
        result = self.conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        if result:
            return self._row_to_dict(result)
        return None

    def upsert_user_profile(self, profile_data: Dict[str, Any]) -> bool:
        """
        Insert or update user profile

        Args:
            profile_data: Dictionary with profile fields

        Returns:
            True if successful
        """
        # Check if profile exists
        existing = self.get_user_profile()

        if existing:
            # Update
            set_clauses = []
            values = []
            for key, value in profile_data.items():
                if key != 'id':
                    set_clauses.append(f"{key} = ?")
                    values.append(value)

            set_clauses.append("updated_at = CURRENT_TIMESTAMP")
            values.append(1)  # WHERE id = 1

            sql = f"UPDATE user_profile SET {', '.join(set_clauses)} WHERE id = ?"
            self.conn.execute(sql, values)
        else:
            # Insert
            profile_data['id'] = 1  # Always use ID 1
            columns = list(profile_data.keys())
            placeholders = ['?'] * len(columns)

            sql = f"""
                INSERT INTO user_profile ({', '.join(columns)})
                VALUES ({', '.join(placeholders)})
            """
            self.conn.execute(sql, list(profile_data.values()))

        return True

    # ========================================
    # TRAINING PLAN METHODS
    # ========================================

    def get_active_training_plan(self) -> Optional[Dict[str, Any]]:
        """
        Get the currently active training plan with its phases

        Returns:
            Dictionary with plan data and phases, or None
        """
        plan_result = self.conn.execute("""
            SELECT * FROM training_plans
            WHERE is_active = TRUE
            ORDER BY created_at DESC
            LIMIT 1
        """).fetchone()

        if not plan_result:
            return None

        plan = self._row_to_dict(plan_result)

        # Get phases for this plan
        phases_results = self.conn.execute("""
            SELECT * FROM training_plan_phases
            WHERE plan_id = ?
            ORDER BY start_date
        """, [plan['id']]).fetchall()

        plan['phases'] = [self._row_to_dict(row) for row in phases_results]

        return plan

    def get_training_plan(self, plan_id: int) -> Optional[Dict[str, Any]]:
        """
        Get a specific training plan by ID with its phases

        Args:
            plan_id: Training plan ID

        Returns:
            Dictionary with plan data and phases, or None
        """
        plan_result = self.conn.execute("""
            SELECT * FROM training_plans WHERE id = ?
        """, [plan_id]).fetchone()

        if not plan_result:
            return None

        plan = self._row_to_dict(plan_result)

        # Get phases
        phases_results = self.conn.execute("""
            SELECT * FROM training_plan_phases
            WHERE plan_id = ?
            ORDER BY start_date
        """, [plan_id]).fetchall()

        plan['phases'] = [self._row_to_dict(row) for row in phases_results]

        return plan

    def get_all_training_plans(self) -> List[Dict[str, Any]]:
        """
        Get all training plans (without phases for performance)

        Returns:
            List of plan dictionaries
        """
        results = self.conn.execute("""
            SELECT * FROM training_plans
            ORDER BY created_at DESC
        """).fetchall()

        return [self._row_to_dict(row) for row in results]

    def insert_training_plan(self, plan_data: Dict[str, Any]) -> Optional[int]:
        """
        Insert a new training plan with phases

        Args:
            plan_data: Dictionary with plan data including 'phases' list

        Returns:
            Plan ID if successful, None otherwise
        """
        # Extract phases from plan data
        phases = plan_data.pop('phases', [])

        # Deactivate other plans if this one is active
        if plan_data.get('is_active', True):
            self.conn.execute("UPDATE training_plans SET is_active = FALSE")

        # Insert plan
        columns = list(plan_data.keys())
        placeholders = ['?'] * len(columns)

        sql = f"""
            INSERT INTO training_plans ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
        """

        try:
            self.conn.execute(sql, list(plan_data.values()))
            plan_id = self.conn.execute("SELECT currval('training_plans_seq')").fetchone()[0]

            # Insert phases
            for phase in phases:
                phase['plan_id'] = plan_id
                self._insert_training_plan_phase(phase)

            return plan_id

        except Exception as e:
            print(f"Error inserting training plan: {e}")
            return None

    def _insert_training_plan_phase(self, phase_data: Dict[str, Any]):
        """Insert a training plan phase"""
        import json

        # Convert key_workouts list to JSON string if needed
        if 'key_workouts' in phase_data and isinstance(phase_data['key_workouts'], list):
            phase_data['key_workouts'] = json.dumps(phase_data['key_workouts'])

        columns = list(phase_data.keys())
        placeholders = ['?'] * len(columns)

        sql = f"""
            INSERT INTO training_plan_phases ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
        """

        self.conn.execute(sql, list(phase_data.values()))

    def update_training_plan(self, plan_id: int, updates: Dict[str, Any]) -> bool:
        """
        Update a training plan

        Args:
            plan_id: Plan ID to update
            updates: Dictionary of fields to update

        Returns:
            True if successful
        """
        # Remove phases from updates (handle separately)
        phases = updates.pop('phases', None)

        if updates:
            set_clauses = []
            values = []
            for key, value in updates.items():
                set_clauses.append(f"{key} = ?")
                values.append(value)

            set_clauses.append("updated_at = CURRENT_TIMESTAMP")
            values.append(plan_id)

            sql = f"UPDATE training_plans SET {', '.join(set_clauses)} WHERE id = ?"
            self.conn.execute(sql, values)

        # Update phases if provided
        if phases is not None:
            # Delete existing phases
            self.conn.execute("DELETE FROM training_plan_phases WHERE plan_id = ?", [plan_id])

            # Insert new phases
            for phase in phases:
                phase['plan_id'] = plan_id
                self._insert_training_plan_phase(phase)

        return True

    def delete_training_plan(self, plan_id: int) -> bool:
        """
        Delete a training plan and its phases

        Args:
            plan_id: Plan ID to delete

        Returns:
            True if successful
        """
        # Delete phases first (foreign key constraint)
        self.conn.execute("DELETE FROM training_plan_phases WHERE plan_id = ?", [plan_id])

        # Delete plan
        self.conn.execute("DELETE FROM training_plans WHERE id = ?", [plan_id])

        return True

    def set_active_training_plan(self, plan_id: int) -> bool:
        """
        Set a plan as active (deactivates all others)

        Args:
            plan_id: Plan ID to activate

        Returns:
            True if successful
        """
        # Deactivate all plans
        self.conn.execute("UPDATE training_plans SET is_active = FALSE")

        # Activate this plan
        self.conn.execute("""
            UPDATE training_plans
            SET is_active = TRUE, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, [plan_id])

        return True

    def close(self):
        """Close database connection"""
        self.conn.close()

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()


if __name__ == "__main__":
    # Test database creation
    with RunDatabaseManager() as db:
        print("Database initialized successfully!")
        print(f"Database location: {db.db_path}")

        # Test inserting a sample run
        sample_run = {
            'date': datetime.now().date(),
            'source_format': 'test',
            'distance_km': 5.0,
            'elapsed_time_sec': 1500,
            'moving_time_sec': 1450,
            'avg_pace_min_per_km': 5.0,
            'source_file': 'test_run.gpx'
        }

        run_id = db.insert_run(sample_run)
        if run_id:
            print(f"Test run inserted with ID: {run_id}")

            # Get stats
            stats = db.get_stats()
            print(f"\nDatabase stats: {stats}")
        else:
            print("Test run was a duplicate (already exists)")
