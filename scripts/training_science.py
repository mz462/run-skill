"""
Training Science Formulas

Implements established training science principles:
- Jack Daniels' VDOT system
- Pfitzinger HR zones
- VO2 max estimation
- Training pace calculations
"""

import math
from typing import Dict, Tuple, Optional


class TrainingScience:
    """Training science calculations and formulas"""

    @staticmethod
    def calculate_vdot(distance_km: float, time_sec: int) -> float:
        """
        Calculate VDOT from race performance using Jack Daniels' formula

        VDOT represents running fitness independent of body weight

        Args:
            distance_km: Race distance in kilometers
            time_sec: Race time in seconds

        Returns:
            VDOT value
        """
        # Convert to meters and minutes
        distance_m = distance_km * 1000
        time_min = time_sec / 60

        # Velocity in meters per minute
        velocity = distance_m / time_min

        # Oxygen cost (VO2) in ml/kg/min
        # Simplified formula based on Daniels' research
        vo2 = -4.60 + 0.182258 * velocity + 0.000104 * (velocity ** 2)

        # Percent of VO2max at this pace
        # Based on time to exhaustion
        t = time_min
        percent_max = 0.8 + 0.1894393 * math.exp(-0.012778 * t) + 0.2989558 * math.exp(-0.1932605 * t)

        # VDOT is the VO2max that would allow this performance
        vdot = vo2 / percent_max

        return round(vdot, 1)

    @staticmethod
    def get_training_paces(vdot: float) -> Dict[str, Dict[str, float]]:
        """
        Get training paces for all workout types based on VDOT

        Uses Jack Daniels' training pace tables

        Args:
            vdot: VDOT value

        Returns:
            Dictionary with pace zones (min/km and min/mile)
        """
        # Calculate critical velocity in m/min
        cv = 29.54 + 5.000663 * vdot - 0.007546 * (vdot ** 2)

        # Easy pace: 59-74% of VDOT (or ~65-78% of HRmax)
        easy_min = 1000 / (cv * 0.74)  # min/km
        easy_max = 1000 / (cv * 0.59)

        # Marathon pace: ~80-85% of VDOT
        marathon_pace = 1000 / (cv * 0.82)

        # Threshold/Tempo pace: 83-88% of VDOT
        threshold_min = 1000 / (cv * 0.88)
        threshold_max = 1000 / (cv * 0.83)

        # Interval pace: 95-100% of VDOT (VO2max)
        interval_min = 1000 / (cv * 1.00)
        interval_max = 1000 / (cv * 0.95)

        # Repetition pace: 105-120% of VDOT
        repetition_min = 1000 / (cv * 1.20)
        repetition_max = 1000 / (cv * 1.05)

        return {
            'easy': {
                'min_per_km': (round(easy_min, 2), round(easy_max, 2)),
                'description': 'Conversational pace, 65-78% HRmax'
            },
            'marathon': {
                'min_per_km': round(marathon_pace, 2),
                'description': 'Marathon race pace, 80-85% VO2max'
            },
            'threshold': {
                'min_per_km': (round(threshold_min, 2), round(threshold_max, 2)),
                'description': 'Comfortably hard, 83-88% VO2max, lactate threshold'
            },
            'interval': {
                'min_per_km': (round(interval_min, 2), round(interval_max, 2)),
                'description': 'Hard effort, 95-100% VO2max, 3-5min intervals'
            },
            'repetition': {
                'min_per_km': (round(repetition_min, 2), round(repetition_max, 2)),
                'description': 'Very hard, 105-120% VO2max, 200-800m repeats'
            }
        }

    @staticmethod
    def calculate_hr_zones_pfitzinger(max_hr: int, resting_hr: Optional[int] = None) -> Dict[str, Dict]:
        """
        Calculate heart rate zones using Pfitzinger methodology

        Args:
            max_hr: Maximum heart rate
            resting_hr: Resting heart rate (optional, for HRR calculation)

        Returns:
            Dictionary with HR zones
        """
        zones = {}

        # Method 1: Percentage of max HR (primary)
        zones['recovery'] = {
            'hr_range': (max_hr * 0.62, max_hr * 0.76),
            'percent_max': '62-76%',
            'description': 'Very easy running, active recovery'
        }

        zones['general_aerobic'] = {
            'hr_range': (max_hr * 0.70, max_hr * 0.81),
            'percent_max': '70-81%',
            'description': 'Easy to moderate, builds aerobic capacity'
        }

        zones['endurance'] = {
            'hr_range': (max_hr * 0.74, max_hr * 0.84),
            'percent_max': '74-84%',
            'description': 'Moderate effort, long runs and marathon pace'
        }

        zones['lactate_threshold'] = {
            'hr_range': (max_hr * 0.83, max_hr * 0.88),
            'percent_max': '83-88%',
            'description': 'Comfortably hard, tempo runs'
        }

        zones['vo2max'] = {
            'hr_range': (max_hr * 0.95, max_hr * 1.00),
            'percent_max': '95-100%',
            'description': 'Hard effort, interval training'
        }

        # Method 2: Heart Rate Reserve (if resting HR available)
        if resting_hr:
            hrr = max_hr - resting_hr

            zones['recovery']['hrr_range'] = (
                resting_hr + hrr * 0.50,
                resting_hr + hrr * 0.70
            )
            zones['general_aerobic']['hrr_range'] = (
                resting_hr + hrr * 0.60,
                resting_hr + hrr * 0.75
            )
            zones['endurance']['hrr_range'] = (
                resting_hr + hrr * 0.65,
                resting_hr + hrr * 0.78
            )
            zones['lactate_threshold']['hrr_range'] = (
                resting_hr + hrr * 0.80,
                resting_hr + hrr * 0.89
            )
            zones['vo2max']['hrr_range'] = (
                resting_hr + hrr * 0.93,
                resting_hr + hrr * 1.00
            )

        # Round all HR values
        for zone in zones.values():
            zone['hr_range'] = (
                round(zone['hr_range'][0]),
                round(zone['hr_range'][1])
            )
            if 'hrr_range' in zone:
                zone['hrr_range'] = (
                    round(zone['hrr_range'][0]),
                    round(zone['hrr_range'][1])
                )

        return zones

    @staticmethod
    def estimate_race_times(vdot: float) -> Dict[str, str]:
        """
        Estimate race times for various distances based on VDOT

        Args:
            vdot: VDOT value

        Returns:
            Dictionary with estimated race times
        """
        # Critical velocity
        cv = 29.54 + 5.000663 * vdot - 0.007546 * (vdot ** 2)

        # Standard race distances in meters
        races = {
            '1500m': 1500,
            '3km': 3000,
            '5km': 5000,
            '10km': 10000,
            'half_marathon': 21097.5,
            'marathon': 42195
        }

        times = {}

        for race_name, distance in races.items():
            # Time in minutes (simplified model)
            # Longer races use lower % of VDOT
            if distance <= 5000:
                percent = 0.98
            elif distance <= 10000:
                percent = 0.95
            elif distance <= 21097.5:
                percent = 0.88
            else:  # Marathon
                percent = 0.82

            time_min = distance / (cv * percent)

            # Format as HH:MM:SS or MM:SS
            hours = int(time_min // 60)
            mins = int(time_min % 60)
            secs = int((time_min % 1) * 60)

            if hours > 0:
                times[race_name] = f"{hours}:{mins:02d}:{secs:02d}"
            else:
                times[race_name] = f"{mins}:{secs:02d}"

        return times

    @staticmethod
    def estimate_vo2max_from_pace(pace_min_per_km: float, avg_hr: int, max_hr: int) -> Optional[float]:
        """
        Estimate VO2 max from pace and heart rate

        Uses relationship between HR and VO2 consumption

        Args:
            pace_min_per_km: Running pace in min/km
            avg_hr: Average heart rate during run
            max_hr: Maximum heart rate

        Returns:
            Estimated VO2 max in ml/kg/min
        """
        if not all([pace_min_per_km, avg_hr, max_hr]):
            return None

        # Velocity in m/min
        velocity = 1000 / pace_min_per_km

        # VO2 at this pace (ml/kg/min)
        vo2 = -4.60 + 0.182258 * velocity + 0.000104 * (velocity ** 2)

        # Percent of max HR
        percent_hr = avg_hr / max_hr

        # Estimate VO2max (assuming linear relationship)
        # This is simplified - actual relationship is slightly non-linear
        vo2max = vo2 / percent_hr

        return round(vo2max, 1)

    @staticmethod
    def format_pace(pace_min_per_km: float) -> str:
        """Format pace as M:SS"""
        minutes = int(pace_min_per_km)
        seconds = int((pace_min_per_km - minutes) * 60)
        return f"{minutes}:{seconds:02d}"


if __name__ == "__main__":
    # Test training science calculations
    print("=" * 60)
    print("TRAINING SCIENCE CALCULATOR")
    print("=" * 60)

    # Example: Half marathon PR
    print("\n📊 Example: Half Marathon 1:31:00 (91 minutes)")
    distance_km = 21.1
    time_sec = 91 * 60  # 91 minutes

    vdot = TrainingScience.calculate_vdot(distance_km, time_sec)
    print(f"VDOT: {vdot}")

    # Training paces
    print("\n🎯 Training Paces:")
    paces = TrainingScience.get_training_paces(vdot)

    for zone_name, zone_data in paces.items():
        print(f"\n{zone_name.upper()}: {zone_data['description']}")
        pace_info = zone_data['min_per_km']
        if isinstance(pace_info, tuple):
            pace_str = f"{TrainingScience.format_pace(pace_info[0])} - {TrainingScience.format_pace(pace_info[1])}"
        else:
            pace_str = TrainingScience.format_pace(pace_info)
        print(f"  Pace: {pace_str} per km")

    # Race predictions
    print("\n🏃 Race Time Predictions:")
    race_times = TrainingScience.estimate_race_times(vdot)
    for race, time in race_times.items():
        print(f"  {race.replace('_', ' ').title()}: {time}")

    # HR Zones
    print("\n❤️  Heart Rate Zones (example: max HR 185, resting 60):")
    hr_zones = TrainingScience.calculate_hr_zones_pfitzinger(185, 60)

    for zone_name, zone_data in hr_zones.items():
        print(f"\n{zone_name.upper().replace('_', ' ')}: {zone_data['description']}")
        hr_range = zone_data['hr_range']
        print(f"  HR Range: {hr_range[0]}-{hr_range[1]} bpm ({zone_data['percent_max']})")
        if 'hrr_range' in zone_data:
            hrr_range = zone_data['hrr_range']
            print(f"  HRR Method: {hrr_range[0]}-{hrr_range[1]} bpm")
