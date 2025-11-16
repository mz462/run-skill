"""
FIT Parser for Garmin/Apple Watch FIT files

Parses FIT files and extracts:
- Full telemetry (GPS, HR, cadence, power if available)
- Session summary data (ground truth)
- Heart rate zones
- Kilometer splits
"""

from fitparse import FitFile
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
import statistics


class FITParser:
    """Parse FIT files from Garmin, Apple Watch, and other devices"""

    @staticmethod
    def parse_fit_file(fit_path: str) -> Dict[str, Any]:
        """
        Parse a FIT file and extract all workout data

        Args:
            fit_path: Path to FIT file

        Returns:
            Dictionary containing normalized workout data
        """
        parser = FITParser()
        return parser._parse(fit_path)

    def _parse(self, fit_path: str) -> Dict[str, Any]:
        """Internal parse method"""
        try:
            fitfile = FitFile(fit_path)

            # Extract session summary (ground truth)
            session = self._extract_session(fitfile)

            # Extract record points (telemetry)
            records = self._extract_records(fitfile)

            if not session and not records:
                raise ValueError("No session or record data found in FIT file")

            # Use session as ground truth, supplement with records
            metrics = self._calculate_metrics(session, records)

            # Calculate splits
            splits = self._generate_splits(records)

            # Calculate HR zones if HR data available
            hr_zones = self._calculate_hr_zones(records)

            # Combine all data
            result = {
                'source_format': 'fit',
                'source_file': Path(fit_path).name,
                **metrics,
                'splits': splits,
                'hr_zones': hr_zones,
                'raw_points': records[:100] if records else []  # Keep first 100 points
            }

            return result

        except Exception as e:
            raise Exception(f"Error parsing FIT file {fit_path}: {e}")

    def _extract_session(self, fitfile: FitFile) -> Optional[Dict[str, Any]]:
        """Extract session summary data (ground truth)"""
        session_data = {}

        for record in fitfile.get_messages('session'):
            for field in record:
                if field.value is not None:
                    session_data[field.name] = field.value

        return session_data if session_data else None

    def _extract_records(self, fitfile: FitFile) -> List[Dict[str, Any]]:
        """Extract record points (telemetry)"""
        records = []

        for record in fitfile.get_messages('record'):
            point = {}

            for field in record:
                if field.value is not None:
                    # Convert semicircles to degrees for lat/lon
                    if field.name in ['position_lat', 'position_long']:
                        point[field.name] = field.value * (180 / 2**31)
                    else:
                        point[field.name] = field.value

            if point:  # Only add if has data
                records.append(point)

        return records

    def _calculate_metrics(self, session: Optional[Dict], records: List[Dict]) -> Dict[str, Any]:
        """Calculate metrics, preferring session summary as ground truth"""
        metrics = {}

        # Date/time
        if session and 'start_time' in session:
            metrics['date'] = session['start_time'].date()
        elif records and 'timestamp' in records[0]:
            metrics['date'] = records[0]['timestamp'].date()

        # Distance (prefer session)
        if session and 'total_distance' in session:
            metrics['distance_km'] = round(session['total_distance'] / 1000, 3)
        elif records:
            # Calculate from records if no session data
            metrics['distance_km'] = self._calculate_distance_from_records(records)

        # Time (prefer session)
        if session:
            if 'total_elapsed_time' in session:
                metrics['elapsed_time_sec'] = int(session['total_elapsed_time'])
            if 'total_timer_time' in session:
                metrics['moving_time_sec'] = int(session['total_timer_time'])

        # Calculate paces
        if metrics.get('distance_km') and metrics.get('moving_time_sec'):
            moving_pace = (metrics['moving_time_sec'] / 60) / metrics['distance_km']
            metrics['moving_pace_min_per_km'] = round(moving_pace, 2)

        if metrics.get('distance_km') and metrics.get('elapsed_time_sec'):
            avg_pace = (metrics['elapsed_time_sec'] / 60) / metrics['distance_km']
            metrics['avg_pace_min_per_km'] = round(avg_pace, 2)

        # Elevation
        if session:
            if 'total_ascent' in session:
                metrics['elevation_gain_m'] = round(float(session['total_ascent']), 1)
            if 'total_descent' in session:
                metrics['elevation_loss_m'] = round(float(session['total_descent']), 1)

        # Heart rate (prefer session, fall back to calculating from records)
        if session:
            if 'avg_heart_rate' in session:
                metrics['avg_hr'] = int(session['avg_heart_rate'])
            if 'max_heart_rate' in session:
                metrics['max_hr'] = int(session['max_heart_rate'])

        # If no HR in session, calculate from records
        if not metrics.get('avg_hr') and records:
            hr_values = [r['heart_rate'] for r in records if 'heart_rate' in r]
            if hr_values:
                metrics['avg_hr'] = int(statistics.mean(hr_values))
                metrics['max_hr'] = int(max(hr_values))
                if not metrics.get('min_hr'):
                    metrics['min_hr'] = int(min(hr_values))

        # Advanced metrics (if available)
        if session:
            if 'avg_cadence' in session:
                # Cadence in FIT is steps/min, but often stored as cycles
                # Double it if seems like cycles
                cadence = session['avg_cadence']
                if cadence < 100:  # Likely cycles, not steps
                    cadence *= 2
                metrics['avg_cadence'] = int(cadence)

            if 'avg_stride_length' in session:
                metrics['avg_stride_length'] = round(session['avg_stride_length'] / 100, 2)  # cm to m

            if 'total_calories' in session:
                metrics['calories'] = int(session['total_calories'])

        return metrics

    def _calculate_distance_from_records(self, records: List[Dict]) -> float:
        """Calculate total distance from GPS records"""
        if not records or len(records) < 2:
            return 0.0

        total_distance = 0.0
        prev_point = None

        for record in records:
            if 'position_lat' in record and 'position_long' in record:
                if prev_point:
                    # Haversine distance
                    import math
                    R = 6371000  # Earth radius in meters

                    lat1 = math.radians(prev_point['position_lat'])
                    lat2 = math.radians(record['position_lat'])
                    delta_lat = lat2 - lat1
                    delta_lon = math.radians(record['position_long'] - prev_point['position_long'])

                    a = (math.sin(delta_lat/2)**2 +
                         math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon/2)**2)
                    c = 2 * math.asin(math.sqrt(a))
                    total_distance += R * c

                prev_point = record

        return round(total_distance / 1000, 3)  # Convert to km

    def _generate_splits(self, records: List[Dict]) -> List[Dict[str, Any]]:
        """Generate kilometer splits from records"""
        if not records:
            return []

        splits = []
        split_distance = 1000  # 1km in meters
        current_split = 1
        split_dist_accum = 0
        split_time_start = None
        split_hr_values = []

        for i, record in enumerate(records):
            if 'distance' not in record:
                continue

            # First record
            if split_time_start is None:
                split_time_start = record.get('timestamp')
                split_start_dist = record.get('distance', 0)

            current_dist = record.get('distance', 0) - split_start_dist
            split_dist_accum = current_dist

            # Collect HR for this segment
            if 'heart_rate' in record:
                split_hr_values.append(record['heart_rate'])

            # Check if we've completed a kilometer
            if split_dist_accum >= split_distance:
                timestamp = record.get('timestamp')
                if timestamp and split_time_start:
                    split_time = (timestamp - split_time_start).total_seconds()

                    # Calculate pace
                    pace = (split_time / 60) / (split_dist_accum / 1000)

                    # Average HR for split
                    avg_hr = int(statistics.mean(split_hr_values)) if split_hr_values else None

                    splits.append({
                        'split_number': current_split,
                        'split_type': 'km',
                        'distance_km': round(split_dist_accum / 1000, 3),
                        'time_sec': int(split_time),
                        'pace_min_per_km': round(pace, 2),
                        'avg_hr': avg_hr,
                        'elevation_change_m': None  # Could calculate from elevation data
                    })

                    # Reset for next split
                    current_split += 1
                    split_start_dist = current_dist + split_start_dist
                    split_dist_accum = 0
                    split_time_start = timestamp
                    split_hr_values = []

        return splits

    def _calculate_hr_zones(self, records: List[Dict]) -> Optional[Dict[str, Any]]:
        """Calculate time in each HR zone"""
        if not records:
            return None

        # Collect all HR values with timestamps
        hr_data = []
        for record in records:
            if 'heart_rate' in record and 'timestamp' in record:
                hr_data.append(record['heart_rate'])

        if not hr_data or len(hr_data) < 2:
            return None

        # Simple zone calculation (without knowing max HR)
        # Use percentiles to define zones
        sorted_hr = sorted(hr_data)
        max_hr = max(hr_data)

        # Define zones as % of observed max
        zones = {
            'zone_1': {'range': (0, max_hr * 0.70), 'name': 'recovery'},
            'zone_2': {'range': (max_hr * 0.70, max_hr * 0.80), 'name': 'aerobic'},
            'zone_3': {'range': (max_hr * 0.80, max_hr * 0.87), 'name': 'tempo'},
            'zone_4': {'range': (max_hr * 0.87, max_hr * 0.95), 'name': 'threshold'},
            'zone_5': {'range': (max_hr * 0.95, max_hr * 1.10), 'name': 'vo2max'},
        }

        # Count time in each zone (assuming 1 second per record)
        total_time = len(hr_data)
        zone_counts = {name: 0 for name in zones.keys()}

        for hr in hr_data:
            for zone_name, zone_info in zones.items():
                if zone_info['range'][0] <= hr < zone_info['range'][1]:
                    zone_counts[zone_name] += 1
                    break

        # Convert to dictionary with percentages
        hr_zones = {}
        for i, (zone_name, zone_info) in enumerate(zones.items(), 1):
            count = zone_counts[zone_name]
            if count > 0:  # Only include zones with time
                hr_zones[zone_info['name']] = {
                    'zone_number': i,
                    'time_sec': count,  # Approximate (1 sec per record)
                    'percentage': round((count / total_time) * 100, 1)
                }

        return hr_zones if hr_zones else None


def parse_fit_file(fit_path: str) -> Dict[str, Any]:
    """
    Convenience function to parse a FIT file

    Args:
        fit_path: Path to FIT file

    Returns:
        Dictionary containing workout data
    """
    return FITParser.parse_fit_file(fit_path)


if __name__ == "__main__":
    # Test with a sample FIT file
    import sys

    if len(sys.argv) > 1:
        fit_file = sys.argv[1]
        print(f"Parsing: {fit_file}")

        try:
            data = parse_fit_file(fit_file)

            print(f"\n=== Workout Summary ===")
            print(f"Date: {data.get('date')}")
            print(f"Distance: {data.get('distance_km')} km")
            print(f"Time: {data.get('elapsed_time_sec')}s")
            print(f"Moving Time: {data.get('moving_time_sec')}s")
            print(f"Avg Pace: {data.get('avg_pace_min_per_km')} min/km")
            print(f"Moving Pace: {data.get('moving_pace_min_per_km')} min/km")

            if data.get('avg_hr'):
                print(f"Avg HR: {data.get('avg_hr')} bpm")
                print(f"Max HR: {data.get('max_hr')} bpm")

            print(f"Elevation Gain: +{data.get('elevation_gain_m')}m")

            print(f"\n=== Splits ({len(data.get('splits', []))}) ===")
            for split in data.get('splits', [])[:5]:
                hr_str = f", HR: {split.get('avg_hr')} bpm" if split.get('avg_hr') else ""
                print(f"Km {split['split_number']}: {split['pace_min_per_km']} min/km ({split['time_sec']}s{hr_str})")

            if data.get('hr_zones'):
                print(f"\n=== HR Zones ===")
                for zone_name, zone_data in data.get('hr_zones').items():
                    print(f"{zone_name.title()}: {zone_data['time_sec']}s ({zone_data['percentage']}%)")

        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("Usage: python fit_parser.py <file.fit>")
        print("\nNote: You'll need an actual FIT file to test this parser")
        print("FIT files are typically exported from Garmin, Apple Watch (via apps), etc.")
