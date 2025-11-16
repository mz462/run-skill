"""
GPX Parser for Apple Health Exports

Parses GPX files and extracts:
- GPS track (lat/lon/elevation)
- Speed data from extensions
- Calculated metrics (distance, pace, elevation gain)
- Kilometer splits
"""

import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
import math


class GPXParser:
    """Parse GPX files from Apple Health exports"""

    # GPX namespaces
    NS = {
        'gpx': 'http://www.topografix.com/GPX/1/1',
        'xsi': 'http://www.w3.org/2001/XMLSchema-instance'
    }

    @staticmethod
    def parse_gpx_file(gpx_path: str) -> Dict[str, Any]:
        """
        Parse a GPX file and extract all workout data

        Args:
            gpx_path: Path to GPX file

        Returns:
            Dictionary containing normalized workout data
        """
        parser = GPXParser()
        return parser._parse(gpx_path)

    def _parse(self, gpx_path: str) -> Dict[str, Any]:
        """Internal parse method"""
        try:
            tree = ET.parse(gpx_path)
            root = tree.getroot()

            # Extract track points
            track_points = self._extract_track_points(root)

            if not track_points:
                raise ValueError("No track points found in GPX file")

            # Calculate metrics from track points
            metrics = self._calculate_metrics(track_points)

            # Extract metadata
            metadata = self._extract_metadata(root, track_points)

            # Combine all data
            result = {
                'source_format': 'gpx',
                'source_file': Path(gpx_path).name,
                **metadata,
                **metrics,
                'raw_points': track_points
            }

            return result

        except Exception as e:
            raise Exception(f"Error parsing GPX file {gpx_path}: {e}")

    def _extract_track_points(self, root: ET.Element) -> List[Dict[str, Any]]:
        """Extract all track points from GPX"""
        points = []

        for trkpt in root.findall('.//gpx:trkpt', self.NS):
            try:
                point = {
                    'lat': float(trkpt.get('lat')),
                    'lon': float(trkpt.get('lon')),
                }

                # Elevation
                ele = trkpt.find('gpx:ele', self.NS)
                if ele is not None and ele.text:
                    point['ele'] = float(ele.text)

                # Time
                time = trkpt.find('gpx:time', self.NS)
                if time is not None and time.text:
                    point['time'] = datetime.fromisoformat(time.text.replace('Z', '+00:00'))

                # Extensions (speed, course, accuracy)
                extensions = trkpt.find('gpx:extensions', self.NS)
                if extensions is not None:
                    for child in extensions:
                        tag = child.tag.split('}')[-1]  # Remove namespace
                        if child.text:
                            if tag == 'speed':
                                point['speed'] = float(child.text)  # m/s
                            elif tag == 'course':
                                point['course'] = float(child.text)
                            elif tag in ['hAcc', 'vAcc']:
                                point[tag] = float(child.text)

                points.append(point)

            except (ValueError, AttributeError) as e:
                # Skip malformed points
                continue

        return points

    def _extract_metadata(self, root: ET.Element, track_points: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Extract metadata from GPX"""
        metadata = {}

        # Try to get workout name/date from track name
        trk_name = root.find('.//gpx:trk/gpx:name', self.NS)
        if trk_name is not None and trk_name.text:
            metadata['name'] = trk_name.text

        # Get date from first track point
        if track_points and 'time' in track_points[0]:
            metadata['date'] = track_points[0]['time'].date()

        return metadata

    def _calculate_metrics(self, track_points: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate all metrics from track points"""

        if len(track_points) < 2:
            return {}

        # Calculate distance and elevation
        total_distance = 0.0
        elevation_gain = 0.0
        elevation_loss = 0.0
        moving_time = 0.0
        stopped_time = 0.0

        speeds = []
        distances = []  # Distance for each segment
        times = []      # Time for each segment

        prev_point = track_points[0]

        for point in track_points[1:]:
            # Calculate distance between points
            dist = self._haversine_distance(
                prev_point['lat'], prev_point['lon'],
                point['lat'], point['lon']
            )
            total_distance += dist
            distances.append(dist)

            # Calculate elevation change
            if 'ele' in prev_point and 'ele' in point:
                ele_change = point['ele'] - prev_point['ele']
                if ele_change > 0:
                    elevation_gain += ele_change
                else:
                    elevation_loss += abs(ele_change)

            # Calculate time delta
            if 'time' in prev_point and 'time' in point:
                time_delta = (point['time'] - prev_point['time']).total_seconds()
                times.append(time_delta)

                # Detect stopped vs moving based on speed
                speed = point.get('speed', 0)
                speeds.append(speed)

                if speed < 0.5:  # Less than 0.5 m/s = stopped
                    stopped_time += time_delta
                else:
                    moving_time += time_delta
            else:
                times.append(0)

            prev_point = point

        # Calculate times
        total_time = 0
        if track_points[0].get('time') and track_points[-1].get('time'):
            total_time = (track_points[-1]['time'] - track_points[0]['time']).total_seconds()

        if moving_time == 0 and stopped_time == 0:
            moving_time = total_time  # Fallback if no speed data

        # Calculate paces
        distance_km = total_distance / 1000.0
        avg_pace = None
        moving_pace = None

        if distance_km > 0:
            if total_time > 0:
                avg_pace = (total_time / 60) / distance_km  # min/km
            if moving_time > 0:
                moving_pace = (moving_time / 60) / distance_km  # min/km

        # Calculate best pace (fastest 1km segment)
        best_pace = self._calculate_best_pace(distances, times)

        # Generate kilometer splits
        splits = self._generate_splits(track_points, distances, times)

        metrics = {
            'distance_km': round(distance_km, 3),
            'elapsed_time_sec': int(total_time),
            'moving_time_sec': int(moving_time),
            'stopped_time_sec': int(stopped_time),
            'avg_pace_min_per_km': round(avg_pace, 2) if avg_pace else None,
            'moving_pace_min_per_km': round(moving_pace, 2) if moving_pace else None,
            'best_pace_min_per_km': round(best_pace, 2) if best_pace else None,
            'elevation_gain_m': round(elevation_gain, 1),
            'elevation_loss_m': round(elevation_loss, 1),
            'avg_hr': None,  # Not available in GPX
            'max_hr': None,
            'min_hr': None,
            'splits': splits
        }

        return metrics

    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Calculate distance between two GPS points using Haversine formula

        Returns distance in meters
        """
        R = 6371000  # Earth's radius in meters

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)

        a = (math.sin(delta_lat / 2) ** 2 +
             math.cos(lat1_rad) * math.cos(lat2_rad) *
             math.sin(delta_lon / 2) ** 2)
        c = 2 * math.asin(math.sqrt(a))

        return R * c

    def _calculate_best_pace(self, distances: List[float], times: List[float]) -> Optional[float]:
        """Calculate best pace for any 1km segment"""
        if not distances or not times:
            return None

        # Use rolling window to find fastest 1km
        target_distance = 1000  # 1km in meters
        best_pace = float('inf')

        cumulative_dist = 0
        cumulative_time = 0
        window_start = 0

        for i in range(len(distances)):
            cumulative_dist += distances[i]
            cumulative_time += times[i]

            # Adjust window to be close to 1km
            while cumulative_dist > target_distance and window_start < i:
                cumulative_dist -= distances[window_start]
                cumulative_time -= times[window_start]
                window_start += 1

            # Calculate pace for this window if close to 1km
            if cumulative_dist >= target_distance * 0.95:  # At least 950m
                pace = (cumulative_time / 60) / (cumulative_dist / 1000)
                if pace < best_pace:
                    best_pace = pace

        return best_pace if best_pace != float('inf') else None

    def _generate_splits(self, track_points: List[Dict[str, Any]],
                        distances: List[float], times: List[float]) -> List[Dict[str, Any]]:
        """Generate kilometer splits"""
        if not distances or not times:
            return []

        splits = []
        split_distance = 1000  # 1km in meters
        current_split = 1
        split_dist_accum = 0
        split_time_accum = 0
        split_ele_start = track_points[0].get('ele')

        for i, (dist, time) in enumerate(zip(distances, times)):
            split_dist_accum += dist
            split_time_accum += time

            # Check if we've completed a kilometer
            if split_dist_accum >= split_distance:
                # Record this split
                pace = (split_time_accum / 60) / (split_dist_accum / 1000)
                ele_change = None
                if split_ele_start is not None and 'ele' in track_points[i+1]:
                    ele_change = track_points[i+1]['ele'] - split_ele_start

                splits.append({
                    'split_number': current_split,
                    'split_type': 'km',
                    'distance_km': round(split_dist_accum / 1000, 3),
                    'time_sec': int(split_time_accum),
                    'pace_min_per_km': round(pace, 2),
                    'avg_hr': None,  # Not available in GPX
                    'elevation_change_m': round(ele_change, 1) if ele_change is not None else None
                })

                # Reset for next split
                current_split += 1
                split_dist_accum = 0
                split_time_accum = 0
                if i+1 < len(track_points):
                    split_ele_start = track_points[i+1].get('ele')

        # Add final partial split if significant distance
        if split_dist_accum > 100:  # More than 100m
            pace = (split_time_accum / 60) / (split_dist_accum / 1000)
            splits.append({
                'split_number': current_split,
                'split_type': 'km',
                'distance_km': round(split_dist_accum / 1000, 3),
                'time_sec': int(split_time_accum),
                'pace_min_per_km': round(pace, 2),
                'avg_hr': None,
                'elevation_change_m': None
            })

        return splits


def parse_gpx_file(gpx_path: str) -> Dict[str, Any]:
    """
    Convenience function to parse a GPX file

    Args:
        gpx_path: Path to GPX file

    Returns:
        Dictionary containing workout data
    """
    return GPXParser.parse_gpx_file(gpx_path)


if __name__ == "__main__":
    # Test with a sample GPX file
    import sys

    if len(sys.argv) > 1:
        gpx_file = sys.argv[1]
    else:
        # Use a recent GPX file for testing
        gpx_file = "workout-routes/route_2025-11-16_11.49am.gpx"

    print(f"Parsing: {gpx_file}")
    try:
        data = parse_gpx_file(gpx_file)

        print(f"\n=== Workout Summary ===")
        print(f"Date: {data.get('date')}")
        print(f"Distance: {data.get('distance_km')} km")
        print(f"Time: {data.get('elapsed_time_sec')}s ({data.get('elapsed_time_sec')//60}:{data.get('elapsed_time_sec')%60:02d})")
        print(f"Moving Time: {data.get('moving_time_sec')}s ({data.get('moving_time_sec')//60}:{data.get('moving_time_sec')%60:02d})")
        print(f"Avg Pace: {data.get('avg_pace_min_per_km')} min/km")
        print(f"Moving Pace: {data.get('moving_pace_min_per_km')} min/km")
        print(f"Best Pace: {data.get('best_pace_min_per_km')} min/km")
        print(f"Elevation Gain: +{data.get('elevation_gain_m')}m")
        print(f"Elevation Loss: -{data.get('elevation_loss_m')}m")

        print(f"\n=== Splits ===")
        for split in data.get('splits', []):
            print(f"Km {split['split_number']}: {split['pace_min_per_km']} min/km ({split['time_sec']}s, {split['distance_km']}km)")

        print(f"\nTotal track points: {len(data.get('raw_points', []))}")

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
