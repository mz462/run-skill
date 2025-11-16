#!/usr/bin/env python3
"""
Migrate Local DuckDB Database to MotherDuck

This script copies all data from your local runs.duckdb to MotherDuck cloud storage.

Usage:
    python3 scripts/migrate_to_motherduck.py

Prerequisites:
    - Set MOTHERDUCK_TOKEN environment variable
    - Have local data/runs.duckdb with data to migrate
"""

import duckdb
import os
import sys
from pathlib import Path


def migrate_to_motherduck(local_db_path: str = "data/runs.duckdb", cloud_db_name: str = "runs_db"):
    """
    Migrate local DuckDB database to MotherDuck

    Args:
        local_db_path: Path to local database file
        cloud_db_name: Name of cloud database in MotherDuck
    """
    # Check for token
    token = os.getenv('MOTHERDUCK_TOKEN')
    if not token:
        print("❌ Error: MOTHERDUCK_TOKEN environment variable not set")
        print("\nSet it with:")
        print("  export MOTHERDUCK_TOKEN='your_token_here'")
        sys.exit(1)

    # Check local database exists
    local_path = Path(local_db_path)
    if not local_path.exists():
        print(f"❌ Error: Local database not found at {local_db_path}")
        sys.exit(1)

    print("=" * 60)
    print("MIGRATING TO MOTHERDUCK")
    print("=" * 60)
    print(f"\nLocal database: {local_db_path}")
    print(f"Cloud database: {cloud_db_name}")
    print(f"Database size: {local_path.stat().st_size / 1024:.1f} KB")
    print()

    # Connect to local database
    print("📂 Opening local database...")
    local_conn = duckdb.connect(str(local_path), read_only=True)

    # Get table counts
    tables = ['runs', 'splits', 'hr_zones', 'vo2max_history']
    local_counts = {}

    for table in tables:
        try:
            result = local_conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            local_counts[table] = result[0] if result else 0
        except:
            local_counts[table] = 0

    print("\nLocal database contents:")
    for table, count in local_counts.items():
        print(f"  {table}: {count} records")

    total_records = sum(local_counts.values())
    if total_records == 0:
        print("\n⚠️  Local database is empty - nothing to migrate")
        local_conn.close()
        return

    print(f"\nTotal records to migrate: {total_records}")
    print()

    # Connect to MotherDuck
    print("🦆 Connecting to MotherDuck...")

    try:
        # Try to connect to existing database
        cloud_conn = duckdb.connect(f"md:{cloud_db_name}?motherduck_token={token}")
    except Exception as e:
        if "no database" in str(e).lower() or "not found" in str(e).lower():
            # Database doesn't exist - create it
            print(f"  Creating new database '{cloud_db_name}' in MotherDuck...")

            # Connect to MotherDuck root and create database
            root_conn = duckdb.connect(f"md:?motherduck_token={token}")
            root_conn.execute(f"CREATE DATABASE {cloud_db_name}")
            root_conn.close()

            # Now connect to the new database
            cloud_conn = duckdb.connect(f"md:{cloud_db_name}?motherduck_token={token}")
            print(f"  ✓ Created database '{cloud_db_name}'")
        else:
            raise

    print("✓ Connected to MotherDuck")
    print()

    # Check if cloud database has data
    cloud_has_data = False
    try:
        result = cloud_conn.execute("SELECT COUNT(*) FROM runs").fetchone()
        if result and result[0] > 0:
            cloud_has_data = True
            print(f"⚠️  WARNING: Cloud database already has {result[0]} runs")
            response = input("Continue and merge data? (y/n): ").lower()
            if response != 'y':
                print("Migration cancelled")
                local_conn.close()
                cloud_conn.close()
                return
    except:
        # Tables don't exist yet - that's fine
        pass

    # Create schema in cloud by using the db_manager's schema creation
    print("📋 Creating schema in MotherDuck...")

    # Import the schema creation from db_manager
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from db_manager import RunDatabaseManager

    # Temporarily create a RunDatabaseManager instance with the cloud connection
    # This will create all tables using the same schema logic
    try:
        # Create sequences
        cloud_conn.execute("CREATE SEQUENCE IF NOT EXISTS runs_seq START 1")
        cloud_conn.execute("CREATE SEQUENCE IF NOT EXISTS splits_seq START 1")
        cloud_conn.execute("CREATE SEQUENCE IF NOT EXISTS hr_zones_seq START 1")
        cloud_conn.execute("CREATE SEQUENCE IF NOT EXISTS vo2max_seq START 1")

        # Create runs table
        cloud_conn.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY DEFAULT nextval('runs_seq'),
                date DATE NOT NULL,
                source_format VARCHAR,
                distance_km DECIMAL(6,3),
                elapsed_time_sec INTEGER,
                moving_time_sec INTEGER,
                stopped_time_sec INTEGER,
                avg_pace_min_per_km DECIMAL(4,2),
                moving_pace_min_per_km DECIMAL(4,2),
                best_pace_min_per_km DECIMAL(4,2),
                elevation_gain_m DECIMAL(6,1),
                elevation_loss_m DECIMAL(6,1),
                avg_hr INTEGER,
                max_hr INTEGER,
                min_hr INTEGER,
                avg_cadence INTEGER,
                avg_stride_length DECIMAL(4,2),
                ground_contact_time INTEGER,
                vertical_oscillation DECIMAL(4,2),
                calories INTEGER,
                vo2max DECIMAL(4,1),
                run_type VARCHAR,
                training_phase VARCHAR,
                weather_temp_f DECIMAL(4,1),
                notes TEXT,
                source_file VARCHAR,
                imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(date, elapsed_time_sec, distance_km)
            )
        """)

        # Create splits table
        cloud_conn.execute("""
            CREATE TABLE IF NOT EXISTS splits (
                id INTEGER PRIMARY KEY DEFAULT nextval('splits_seq'),
                run_id INTEGER,
                split_number INTEGER,
                split_type VARCHAR,
                distance_km DECIMAL(6,3),
                time_sec INTEGER,
                pace_min_per_km DECIMAL(4,2),
                avg_hr INTEGER,
                elevation_change_m DECIMAL(5,1),
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
        """)

        # Create hr_zones table
        cloud_conn.execute("""
            CREATE TABLE IF NOT EXISTS hr_zones (
                id INTEGER PRIMARY KEY DEFAULT nextval('hr_zones_seq'),
                run_id INTEGER,
                zone_number INTEGER,
                zone_name VARCHAR,
                time_sec INTEGER,
                percentage DECIMAL(5,2),
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
        """)

        # Create vo2max_history table
        cloud_conn.execute("""
            CREATE TABLE IF NOT EXISTS vo2max_history (
                id INTEGER PRIMARY KEY DEFAULT nextval('vo2max_seq'),
                date DATE NOT NULL,
                vo2max DECIMAL(4,1),
                source VARCHAR,
                run_id INTEGER,
                notes TEXT,
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
        """)

        # Create indexes
        cloud_conn.execute("CREATE INDEX IF NOT EXISTS idx_runs_date ON runs(date)")
        cloud_conn.execute("CREATE INDEX IF NOT EXISTS idx_runs_source ON runs(source_format)")
        cloud_conn.execute("CREATE INDEX IF NOT EXISTS idx_splits_run_id ON splits(run_id)")

        print("✓ Schema created")
    except Exception as e:
        print(f"  Warning: {e}")

    print()

    # Copy data table by table
    print("📤 Copying data to cloud...")

    for table in tables:
        if local_counts[table] == 0:
            continue

        print(f"\n  Copying {table} ({local_counts[table]} records)...")

        try:
            # Read all data from local table
            local_data = local_conn.execute(f"SELECT * FROM {table}").fetchall()
            columns = [desc[0] for desc in local_conn.description]

            if not local_data:
                print(f"    (empty)")
                continue

            # Get column names
            column_list = ', '.join(columns)
            placeholders = ', '.join(['?' for _ in columns])

            # Insert into cloud database
            insert_sql = f"INSERT INTO {table} ({column_list}) VALUES ({placeholders})"

            # Batch insert
            batch_size = 100
            for i in range(0, len(local_data), batch_size):
                batch = local_data[i:i + batch_size]
                for row in batch:
                    try:
                        cloud_conn.execute(insert_sql, list(row))
                    except Exception as e:
                        # Skip duplicates
                        if "UNIQUE" not in str(e) and "duplicate" not in str(e).lower():
                            print(f"    Warning: {e}")

            print(f"    ✓ Copied {local_counts[table]} records")

        except Exception as e:
            print(f"    ❌ Error copying {table}: {e}")

    # Verify migration
    print("\n" + "=" * 60)
    print("VERIFYING MIGRATION")
    print("=" * 60)

    cloud_counts = {}
    for table in tables:
        try:
            result = cloud_conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            cloud_counts[table] = result[0] if result else 0
        except:
            cloud_counts[table] = 0

    print("\nCloud database contents:")
    for table, count in cloud_counts.items():
        local_count = local_counts[table]
        status = "✓" if count >= local_count else "⚠️"
        print(f"  {status} {table}: {count} records (local had {local_count})")

    total_cloud = sum(cloud_counts.values())
    print(f"\nTotal records in cloud: {total_cloud}")

    # Close connections
    local_conn.close()
    cloud_conn.close()

    print("\n" + "=" * 60)
    if total_cloud >= total_records:
        print("✓ MIGRATION SUCCESSFUL")
    else:
        print("⚠️  MIGRATION COMPLETED WITH WARNINGS")
    print("=" * 60)
    print("\nYour data is now in MotherDuck cloud!")
    print("Future runs will automatically sync to cloud when MOTHERDUCK_TOKEN is set.")
    print()


if __name__ == "__main__":
    migrate_to_motherduck()
