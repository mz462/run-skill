"""
Historical Import Script

One-time bulk import of existing GPX files and optional export.xml data
"""

import sys
from pathlib import Path
import json
from datetime import datetime
from typing import List, Dict, Any
import argparse

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from parsers.gpx_parser import parse_gpx_file
from db_manager import RunDatabaseManager


class HistoricalImporter:
    """Import historical workout data from GPX files"""

    def __init__(self, db_path: str = "data/runs.duckdb"):
        self.db = RunDatabaseManager(db_path)
        self.stats = {
            'total_files': 0,
            'imported': 0,
            'duplicates': 0,
            'errors': 0,
            'error_files': []
        }

    def import_gpx_directory(self, gpx_dir: str, progress: bool = True):
        """
        Import all GPX files from a directory

        Args:
            gpx_dir: Path to directory containing GPX files
            progress: Show progress bar
        """
        gpx_path = Path(gpx_dir)

        if not gpx_path.exists():
            raise ValueError(f"Directory not found: {gpx_dir}")

        # Find all GPX files
        gpx_files = sorted(gpx_path.glob("*.gpx"))
        self.stats['total_files'] = len(gpx_files)

        print(f"Found {len(gpx_files)} GPX files in {gpx_dir}")
        print("Starting import...\n")

        # Import each file
        for i, gpx_file in enumerate(gpx_files, 1):
            if progress:
                self._print_progress(i, len(gpx_files), gpx_file.name)

            try:
                # Parse GPX file
                run_data = parse_gpx_file(str(gpx_file))

                # Insert into database
                run_id = self.db.insert_run(run_data)

                if run_id:
                    self.stats['imported'] += 1
                else:
                    self.stats['duplicates'] += 1

            except Exception as e:
                self.stats['errors'] += 1
                self.stats['error_files'].append({
                    'file': str(gpx_file.name),
                    'error': str(e)
                })

        if progress:
            print()  # New line after progress

    def _print_progress(self, current: int, total: int, filename: str):
        """Print progress bar"""
        bar_length = 40
        progress = current / total
        filled = int(bar_length * progress)
        bar = '█' * filled + '░' * (bar_length - filled)

        # Truncate filename if too long
        display_name = filename if len(filename) <= 30 else filename[:27] + "..."

        print(f'\r[{bar}] {current}/{total} ({progress*100:.1f}%) - {display_name}', end='', flush=True)

    def print_summary(self):
        """Print import summary"""
        print("\n" + "=" * 60)
        print("IMPORT SUMMARY")
        print("=" * 60)
        print(f"Total files processed: {self.stats['total_files']}")
        print(f"Successfully imported: {self.stats['imported']}")
        print(f"Duplicates skipped: {self.stats['duplicates']}")
        print(f"Errors: {self.stats['errors']}")

        if self.stats['error_files']:
            print(f"\nError details:")
            for error in self.stats['error_files'][:10]:  # Show first 10 errors
                print(f"  - {error['file']}: {error['error']}")
            if len(self.stats['error_files']) > 10:
                print(f"  ... and {len(self.stats['error_files']) - 10} more errors")

        # Get database stats
        db_stats = self.db.get_stats()
        print("\n" + "=" * 60)
        print("DATABASE STATS")
        print("=" * 60)
        print(f"Total runs in database: {db_stats['total_runs']}")
        print(f"Total distance: {db_stats['total_distance_km']:.2f} km")
        print(f"Date range: {db_stats['earliest_run']} to {db_stats['latest_run']}")
        print(f"Runs with HR data: {db_stats['runs_with_hr']}")

        print("\nRuns by source:")
        for source, count in db_stats['runs_by_source'].items():
            print(f"  - {source}: {count}")

        print("\n" + "=" * 60)

    def save_import_status(self, output_path: str = "data/import_status.json"):
        """Save import status to file"""
        status = {
            'import_date': datetime.now().isoformat(),
            'stats': self.stats,
            'db_stats': self.db.get_stats()
        }

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(status, f, indent=2, default=str)

        print(f"Import status saved to: {output_path}")

    def close(self):
        """Close database connection"""
        self.db.close()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Import historical GPX workout data")
    parser.add_argument(
        '--gpx-dir',
        default='workout-routes',
        help='Directory containing GPX files (default: workout-routes)'
    )
    parser.add_argument(
        '--db',
        default='data/runs.duckdb',
        help='Database path (default: data/runs.duckdb)'
    )
    parser.add_argument(
        '--export-xml',
        help='Optional path to Apple Health export.xml for HR data enrichment (not yet implemented)'
    )
    parser.add_argument(
        '--no-progress',
        action='store_true',
        help='Disable progress bar'
    )

    args = parser.parse_args()

    # Create importer
    importer = HistoricalImporter(db_path=args.db)

    try:
        # Import GPX files
        importer.import_gpx_directory(
            args.gpx_dir,
            progress=not args.no_progress
        )

        # TODO: Import export.xml if provided
        if args.export_xml:
            print("\nNote: export.xml parsing not yet implemented")
            print("HR data enrichment will be added in future version")

        # Print summary
        importer.print_summary()

        # Save status
        importer.save_import_status()

        print("\n✅ Historical import completed successfully!")

    except Exception as e:
        print(f"\n❌ Error during import: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    finally:
        importer.close()


if __name__ == "__main__":
    main()
