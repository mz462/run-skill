"""
Run Analysis Engine

Analyzes running workouts and generates insights based on:
- Current run data
- Historical context
- User profile and goals
- Training science principles
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import json

sys.path.insert(0, str(Path(__file__).parent))

from db_manager import RunDatabaseManager
from training_plan_manager import TrainingPlanManager
from training_science import TrainingScience


class RunAnalyzer:
    """Analyze running workouts with historical context and training plan awareness"""

    def __init__(self, db_path: str = "data/runs.duckdb", db_manager: Optional[RunDatabaseManager] = None):
        """
        Initialize run analyzer

        Args:
            db_path: Path to database (ignored if db_manager provided)
            db_manager: Optional database manager instance
        """
        self.db = db_manager if db_manager else RunDatabaseManager(db_path)
        self.profile = self._load_profile()
        self.plan_manager = TrainingPlanManager(db_manager=self.db)

    def _load_profile(self) -> Dict[str, Any]:
        """Load user profile from database"""
        profile_data = self.db.get_user_profile()

        if not profile_data:
            return self._get_default_profile()

        # Convert database format to expected profile format
        return {
            'name': profile_data.get('name', 'Runner'),
            'units': {
                'pace': profile_data.get('pace_unit', 'min_per_km'),
                'distance': profile_data.get('distance_unit', 'km'),
                'temperature': profile_data.get('temperature_unit', 'fahrenheit')
            },
            'physiology': {
                'max_hr': profile_data.get('max_hr'),
                'resting_hr': profile_data.get('resting_hr'),
                'vo2max_current': profile_data.get('vo2max_current'),
                'vo2max_peak': profile_data.get('vo2max_peak'),
                'weight_kg': profile_data.get('weight_kg')
            },
            'training': {
                'current_phase': profile_data.get('current_phase', 'base'),
                'weekly_volume_target_km': profile_data.get('weekly_volume_target_km'),
                'long_run_target_km': profile_data.get('long_run_target_km'),
                'race_goal': profile_data.get('race_goal')
            },
            'personal_records': {
                '5k': self._seconds_to_time_str(profile_data.get('pr_5k_seconds')),
                '10k': self._seconds_to_time_str(profile_data.get('pr_10k_seconds')),
                'half_marathon': self._seconds_to_time_str(profile_data.get('pr_half_marathon_seconds')),
                'marathon': self._seconds_to_time_str(profile_data.get('pr_marathon_seconds'))
            },
            'preferences': {
                'auto_detect_run_type': profile_data.get('auto_detect_run_type', True),
                'include_walk_breaks': profile_data.get('include_walk_breaks', True),
                'min_distance_km': profile_data.get('min_distance_km', 1.0)
            }
        }

    def _seconds_to_time_str(self, seconds: Optional[int]) -> Optional[str]:
        """Convert seconds to time string (HH:MM:SS or MM:SS)"""
        if not seconds:
            return None

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        if hours > 0:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes}:{secs:02d}"

    def _get_default_profile(self) -> Dict[str, Any]:
        """Get default profile if file doesn't exist"""
        return {
            "name": "Runner",
            "units": {"pace": "min_per_km", "distance": "km", "temperature": "fahrenheit"},
            "physiology": {},
            "training": {"current_phase": "base"},
            "personal_records": {},
            "preferences": {"auto_detect_run_type": True, "min_distance_km": 1.0}
        }

    def analyze_run(self, run_id: int) -> Dict[str, Any]:
        """
        Analyze a specific run with training plan context

        Args:
            run_id: Run ID in database

        Returns:
            Dictionary containing comprehensive analysis
        """
        # Get run data
        run = self.db.get_run_by_id(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")

        # Get historical context
        recent_runs = self.db.get_recent_runs(limit=30)

        # Get training plan context
        plan_context = self.plan_manager.get_plan_summary() if self.plan_manager.has_plan() else None

        # Get VO2 max trend
        vo2_trend = self.db.get_vo2max_trend(days=90)

        # Get personal records
        prs = self.db.get_personal_records()

        # Get weekly volume context
        weekly_volumes = self.db.get_weekly_volume(weeks=4)

        # Build comprehensive analysis
        analysis = {
            'summary': self._build_summary(run),
            'training_context': self._build_training_context(plan_context, vo2_trend, weekly_volumes),
            'highlights': self._identify_highlights(run, recent_runs, prs, vo2_trend),
            'pacing_analysis': self._analyze_pacing(run),
            'elevation_analysis': self._analyze_elevation(run),
            'comparisons': self._compare_to_history(run, recent_runs),
            'vo2max_analysis': self._analyze_vo2max(run, vo2_trend),
            'insights': self._generate_insights(run, recent_runs, plan_context, vo2_trend, prs),
            'recommendations': self._generate_recommendations(run, recent_runs, plan_context, weekly_volumes, prs),
            'next_workouts': self._suggest_next_workouts(run, plan_context, weekly_volumes)
        }

        return analysis

    def _build_summary(self, run: Dict[str, Any]) -> Dict[str, Any]:
        """Build run summary"""
        return {
            'date': str(run['date']),
            'distance_km': float(run['distance_km']) if run['distance_km'] else 0,
            'elapsed_time': self._format_time(run['elapsed_time_sec']),
            'moving_time': self._format_time(run['moving_time_sec']),
            'avg_pace': self._format_pace(run['avg_pace_min_per_km']),
            'moving_pace': self._format_pace(run['moving_pace_min_per_km']),
            'elevation_gain_m': float(run['elevation_gain_m']) if run['elevation_gain_m'] else 0,
            'avg_hr': run['avg_hr'],
            'run_type': self._detect_run_type(run)
        }

    def _build_training_context(
        self,
        plan_context: Optional[Dict[str, Any]],
        vo2_trend: Dict[str, Any],
        weekly_volumes: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Build training plan and fitness context"""
        context = {}

        if plan_context and plan_context.get('phase_progress'):
            progress = plan_context['phase_progress']
            context['current_phase'] = {
                'name': progress['phase_name'].title(),
                'week': f"Week {progress['week_number']} of {progress['total_weeks']}",
                'focus': progress['focus'],
                'weekly_volume_target_km': progress['weekly_volume_target_km'],
                'long_run_target_km': progress['long_run_target_km']
            }

            if plan_context.get('race_countdown'):
                countdown = plan_context['race_countdown']
                context['race_goal'] = {
                    'race': countdown['goal_race'],
                    'weeks_until': countdown['weeks_until_race'],
                    'goal_time': countdown['goal_time']
                }

        # Current weekly volume
        if weekly_volumes:
            current_week = weekly_volumes[0]
            context['current_week_volume'] = {
                'distance_km': current_week['total_distance_km'],
                'num_runs': current_week['num_runs']
            }

        # VO2 max trajectory
        if vo2_trend and vo2_trend.get('trend') != 'insufficient_data':
            context['fitness_trend'] = {
                'vo2max_current': vo2_trend['last_measurement']['vo2max'],
                'vo2max_change': vo2_trend['change'],
                'trend': vo2_trend['trend']
            }

        return context

    def _analyze_vo2max(self, run: Dict[str, Any], vo2_trend: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze VO2 max trends and implications"""
        if vo2_trend.get('trend') == 'insufficient_data':
            return {'status': 'insufficient_data'}

        analysis = {
            'current_vo2max': vo2_trend['last_measurement']['vo2max'],
            'trend': vo2_trend['trend'],
            'change_90_days': vo2_trend['change'],
            'measurements': vo2_trend['measurements'][-10:]  # Last 10
        }

        # Estimate race times based on current VO2 max
        current_vdot = vo2_trend['last_measurement']['vo2max']
        race_times = TrainingScience.estimate_race_times(current_vdot)
        analysis['predicted_race_times'] = race_times

        # Get training paces
        paces = TrainingScience.get_training_paces(current_vdot)
        analysis['recommended_paces'] = paces

        return analysis

    def _identify_highlights(
        self,
        run: Dict[str, Any],
        recent_runs: List[Dict[str, Any]],
        prs: Dict[str, Any],
        vo2_trend: Dict[str, Any]
    ) -> List[str]:
        """Identify notable achievements or observations"""
        highlights = []

        distance = float(run['distance_km']) if run['distance_km'] else 0

        # Check if PR
        for race_name, pr_data in prs.items():
            pr_dist = pr_data['distance_km']
            if abs(distance - pr_dist) / pr_dist < 0.05:  # Within 5%
                if run['moving_pace_min_per_km'] and run['moving_pace_min_per_km'] < pr_data['pace_min_per_km']:
                    highlights.append(f"New {race_name.replace('_', ' ').upper()} PR!")

        # Check if longest run
        if recent_runs:
            max_distance = max([float(r['distance_km']) for r in recent_runs if r['distance_km']], default=0)
            if distance >= max_distance and distance > 0:
                highlights.append(f"Longest run in recent history ({distance:.2f} km)")

        # VO2 max improvements
        if vo2_trend and vo2_trend.get('trend') == 'improving':
            highlights.append(f"Fitness improving: VO2 max +{vo2_trend['change']:.1f} in last 90 days")

        # Check for good pace
        if run['moving_pace_min_per_km'] and run['moving_pace_min_per_km'] < 6.0:
            highlights.append(f"Strong pace: {self._format_pace(run['moving_pace_min_per_km'])}/km")

        # Check for significant elevation
        if run['elevation_gain_m'] and run['elevation_gain_m'] > 100:
            highlights.append(f"Significant elevation gain: {run['elevation_gain_m']:.0f}m")

        # Check for long duration
        if run['moving_time_sec'] and run['moving_time_sec'] > 3600:  # > 1 hour
            highlights.append(f"Long run: {self._format_time(run['moving_time_sec'])} moving time")

        return highlights if highlights else ["Completed workout successfully"]

    def _analyze_pacing(self, run: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze pacing strategy"""
        # Get splits
        splits = self.db.conn.execute("""
            SELECT * FROM splits WHERE run_id = ? ORDER BY split_number
        """, [run['id']]).fetchall()

        if not splits or len(splits) < 2:
            return {"split_consistency": "insufficient_data"}

        # Calculate pace variability
        paces = [s[5] for s in splits if s[5]]  # pace_min_per_km is index 5
        if not paces:
            return {"split_consistency": "insufficient_data"}

        avg_pace = sum(paces) / len(paces)
        variability = sum(abs(p - avg_pace) for p in paces) / len(paces)

        # Classify consistency
        if variability < 0.1:
            consistency = "excellent"
        elif variability < 0.2:
            consistency = "good"
        elif variability < 0.4:
            consistency = "variable"
        else:
            consistency = "inconsistent"

        # Check for negative split (faster second half)
        mid_point = len(paces) // 2
        first_half = sum(paces[:mid_point]) / mid_point if mid_point > 0 else 0
        second_half = sum(paces[mid_point:]) / (len(paces) - mid_point) if mid_point < len(paces) else 0

        negative_split = second_half < first_half if (first_half and second_half) else None
        fade_percentage = ((second_half - first_half) / first_half * 100) if first_half else None

        return {
            'split_consistency': consistency,
            'pace_variability': round(variability, 2),
            'negative_split': negative_split,
            'fade_percentage': round(fade_percentage, 1) if fade_percentage else None,
            'num_splits': len(splits)
        }

    def _analyze_elevation(self, run: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze elevation impact"""
        if not run['elevation_gain_m'] or not run['distance_km']:
            return {"note": "No elevation data available"}

        gain = float(run['elevation_gain_m'])
        distance = float(run['distance_km'])

        avg_grade = (gain / (distance * 1000)) * 100  # % grade

        # Classify terrain
        if avg_grade < 0.5:
            terrain = "flat"
        elif avg_grade < 1.5:
            terrain = "rolling"
        elif avg_grade < 3:
            terrain = "hilly"
        else:
            terrain = "mountainous"

        return {
            'total_gain_m': round(gain, 1),
            'avg_grade_pct': round(avg_grade, 1),
            'terrain_type': terrain,
            'elevation_per_km': round(gain / distance, 1)
        }

    def _compare_to_history(self, run: Dict[str, Any], recent_runs: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Compare current run to historical data"""
        if not recent_runs or len(recent_runs) < 2:
            return {"note": "Insufficient historical data for comparison"}

        # Filter to similar distances (±20%)
        current_dist = float(run['distance_km']) if run['distance_km'] else 0
        similar_runs = [
            r for r in recent_runs
            if r['distance_km'] and
            abs(float(r['distance_km']) - current_dist) / current_dist < 0.2
        ]

        if not similar_runs:
            return {"note": "No similar runs found for comparison"}

        # Compare pace
        current_pace = run['moving_pace_min_per_km']
        if current_pace and similar_runs:
            avg_pace = sum([r['moving_pace_min_per_km'] for r in similar_runs if r['moving_pace_min_per_km']]) / len([r for r in similar_runs if r['moving_pace_min_per_km']])

            pace_diff = current_pace - avg_pace
            pace_improvement = (pace_diff / avg_pace) * 100

            # Calculate percentile
            paces = sorted([r['moving_pace_min_per_km'] for r in similar_runs if r['moving_pace_min_per_km']])
            better_count = sum(1 for p in paces if current_pace <= p)
            percentile = (better_count / len(paces) * 100) if paces else 0

            return {
                'similar_runs_count': len(similar_runs),
                'avg_pace_similar': round(avg_pace, 2),
                'pace_difference': round(pace_diff, 2),
                'pace_improvement_pct': round(pace_improvement, 1),
                'percentile': round(percentile, 0)
            }

        return {"note": "Insufficient pace data for comparison"}

    def _detect_run_type(self, run: Dict[str, Any]) -> str:
        """Auto-detect run type based on characteristics"""
        if not run['distance_km']:
            return "unknown"

        distance = float(run['distance_km'])
        pace = run['moving_pace_min_per_km']

        # Simple heuristics
        if distance < 3:
            return "recovery"
        elif distance > 15:
            return "long"
        elif pace and pace < 5.0:
            return "tempo"
        elif distance >= 5 and distance <= 12:
            return "easy"
        else:
            return "moderate"

    def _generate_insights(
        self,
        run: Dict[str, Any],
        recent_runs: List[Dict[str, Any]],
        plan_context: Optional[Dict[str, Any]],
        vo2_trend: Dict[str, Any],
        prs: Dict[str, Any]
    ) -> List[str]:
        """Generate context-aware insights about the run"""
        insights = []

        # Training phase context
        if plan_context and plan_context.get('phase_progress'):
            phase = plan_context['phase_progress']
            insights.append(
                f"{phase['phase_name'].title()} phase - Week {phase['week_number']}/{phase['total_weeks']}: "
                f"{phase['focus']}"
            )

        # VO2 max trajectory insight
        if vo2_trend and vo2_trend.get('trend') != 'insufficient_data':
            if vo2_trend['trend'] == 'improving':
                insights.append(
                    f"Fitness trending up: VO2 max improved by {vo2_trend['change']:.1f} "
                    f"({vo2_trend['change_pct']:.1f}%) over 90 days"
                )

                # Compare to historical peak if available
                if prs:
                    # Estimate historical peak VO2 max from PRs
                    pass  # Future enhancement

        # Pacing insights
        pacing = self._analyze_pacing(run)
        if pacing.get('split_consistency') == 'excellent':
            insights.append("Excellent pacing control - very consistent splits throughout")
        elif pacing.get('split_consistency') == 'inconsistent':
            insights.append("Pacing was inconsistent - consider using a watch/metronome for better rhythm")

        if pacing.get('negative_split'):
            insights.append("Great execution with negative split - strong finish")

        # Elevation insights
        elevation = self._analyze_elevation(run)
        if elevation.get('terrain_type') in ['hilly', 'mountainous']:
            insights.append(f"Handled {elevation.get('terrain_type')} terrain well - adjust pace expectations")

        # Volume insights relative to plan
        if recent_runs and len(recent_runs) >= 7:
            week_ago = datetime.now() - timedelta(days=7)
            recent_week = [r for r in recent_runs if r['date'] and datetime.strptime(str(r['date']), '%Y-%m-%d') >= week_ago]
            weekly_distance = sum([float(r['distance_km']) for r in recent_week if r['distance_km']])

            if plan_context and plan_context.get('phase_progress'):
                target_volume = plan_context['phase_progress']['weekly_volume_target_km']
                volume_pct = (weekly_distance / target_volume * 100) if target_volume else 0

                if volume_pct > 0:
                    insights.append(
                        f"Weekly volume: {weekly_distance:.1f}km "
                        f"({volume_pct:.0f}% of {target_volume}km target)"
                    )
            elif weekly_distance > 40:
                insights.append(f"High weekly volume: {weekly_distance:.1f}km - ensure adequate recovery")
            elif weekly_distance < 15:
                insights.append(f"Low weekly volume: {weekly_distance:.1f}km - room to gradually increase")

        return insights if insights else ["Run completed - keep building consistency"]

    def _generate_recommendations(
        self,
        run: Dict[str, Any],
        recent_runs: List[Dict[str, Any]],
        plan_context: Optional[Dict[str, Any]],
        weekly_volumes: List[Dict[str, Any]],
        prs: Dict[str, Any]
    ) -> List[str]:
        """Generate context-aware training recommendations"""
        recommendations = []

        run_type = self._detect_run_type(run)
        distance = float(run['distance_km']) if run['distance_km'] else 0

        # Recovery recommendations based on run type and intensity
        if run_type == 'long':
            recommendations.append("Follow up with easy recovery runs for 2-3 days")
            if run.get('avg_hr') and run['avg_hr'] > 150:
                recommendations.append("Elevated HR for long run - ensure extra recovery and hydration")
        elif run_type == 'recovery':
            recommendations.append("Good recovery effort - ready for harder workout tomorrow")

        # Plan-specific recommendations
        if plan_context and plan_context.get('phase_progress'):
            phase = plan_context['phase_progress']

            # Volume tracking
            if weekly_volumes:
                current_volume = weekly_volumes[0]['total_distance_km']
                target_volume = phase['weekly_volume_target_km']

                if current_volume < target_volume * 0.7:
                    recommendations.append(
                        f"Below weekly volume target ({current_volume:.1f}km / {target_volume}km) - "
                        f"plan additional easy runs"
                    )
                elif current_volume > target_volume * 1.1:
                    recommendations.append(
                        f"Exceeding volume target - consider rest day to prevent overtraining"
                    )

            # Phase-specific guidance
            if phase['phase_name'] == 'recovery':
                recommendations.append("Recovery phase: Focus on easy efforts and sleep quality")
            elif phase['phase_name'] == 'build':
                recommendations.append(
                    f"Build phase: Incorporate key workouts - {', '.join(phase['key_workouts'])}"
                )
            elif phase['phase_name'] == 'peak':
                recommendations.append("Peak phase: Maintain quality over quantity, respect rest days")
            elif phase['phase_name'] == 'taper':
                recommendations.append("Taper: Reduce volume 20-30%, maintain intensity through pace work")

        # Distance progression
        if distance > 0 and recent_runs:
            recent_distances = [float(r['distance_km']) for r in recent_runs[:5] if r['distance_km']]
            if recent_distances:
                avg_recent = sum(recent_distances) / len(recent_distances)
                if distance > avg_recent * 1.3:
                    recommendations.append(
                        "Significant distance increase - monitor for fatigue and reduce volume if needed"
                    )

        # General recommendations if none yet
        if not recommendations:
            recommendations.append("Continue building consistency with your training")

        return recommendations

    def _suggest_next_workouts(
        self,
        run: Dict[str, Any],
        plan_context: Optional[Dict[str, Any]],
        weekly_volumes: List[Dict[str, Any]]
    ) -> List[Dict[str, str]]:
        """Suggest specific next workouts based on training context"""
        next_workouts = []

        run_type = self._detect_run_type(run)

        if not plan_context or not plan_context.get('phase_progress'):
            # No plan - provide general suggestions
            if run_type == 'long':
                next_workouts.append({
                    'day': 'Tomorrow',
                    'type': 'Recovery',
                    'description': '4-6 km easy pace, focus on form'
                })
                next_workouts.append({
                    'day': 'Day after tomorrow',
                    'type': 'Easy',
                    'description': '6-8 km comfortable pace'
                })
            else:
                next_workouts.append({
                    'day': 'Next run',
                    'type': 'Easy/Long',
                    'description': 'Continue building base with easy or long run'
                })

            return next_workouts

        # Plan-aware suggestions
        phase = plan_context['phase_progress']
        key_workouts = phase.get('key_workouts', [])

        # Determine what's needed this week
        current_volume = weekly_volumes[0]['total_distance_km'] if weekly_volumes else 0
        target_volume = phase['weekly_volume_target_km']
        remaining_km = max(0, target_volume - current_volume)

        if remaining_km > 0:
            # Suggest workouts to meet volume
            if 'tempo' in key_workouts and run_type != 'tempo':
                next_workouts.append({
                    'day': 'Midweek',
                    'type': 'Tempo',
                    'description': f'Warm up, then 20-30 min at threshold pace'
                })

            if 'intervals' in key_workouts and run_type not in ['tempo', 'intervals']:
                next_workouts.append({
                    'day': 'This week',
                    'type': 'Intervals',
                    'description': '6-8 x 800m at VO2max pace with equal rest'
                })

            if 'long' in key_workouts and run_type != 'long':
                long_target = phase.get('long_run_target_km', 15)
                next_workouts.append({
                    'day': 'Weekend',
                    'type': 'Long Run',
                    'description': f'{long_target}km at easy pace'
                })

            # Fill remaining volume with easy runs
            if len(next_workouts) < 2:
                easy_km = min(10, remaining_km / 2)
                next_workouts.append({
                    'day': 'Next available',
                    'type': 'Easy',
                    'description': f'{easy_km:.0f}km easy pace to build volume'
                })

        return next_workouts[:3]  # Max 3 suggestions

    def _format_time(self, seconds: int) -> str:
        """Format seconds as HH:MM:SS or MM:SS"""
        if not seconds:
            return "0:00"

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        if hours > 0:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes}:{secs:02d}"

    def _format_pace(self, pace_min_per_km: float) -> str:
        """Format pace as M:SS"""
        if not pace_min_per_km:
            return "N/A"

        minutes = int(pace_min_per_km)
        seconds = int((pace_min_per_km - minutes) * 60)
        return f"{minutes}:{seconds:02d}"

    def get_summary_stats(self, days: int = 30) -> Dict[str, Any]:
        """Get summary statistics for recent period"""
        cutoff_date = datetime.now() - timedelta(days=days)
        recent = self.db.get_runs_by_date_range(cutoff_date, datetime.now())

        if not recent:
            return {"message": f"No runs found in last {days} days"}

        total_distance = sum([float(r['distance_km']) for r in recent if r['distance_km']])
        total_time = sum([r['moving_time_sec'] for r in recent if r['moving_time_sec']])

        paces = [r['moving_pace_min_per_km'] for r in recent if r['moving_pace_min_per_km']]
        avg_pace = sum(paces) / len(paces) if paces else 0

        return {
            'period_days': days,
            'total_runs': len(recent),
            'total_distance_km': round(total_distance, 1),
            'total_time': self._format_time(total_time),
            'avg_distance_per_run': round(total_distance / len(recent), 1),
            'avg_pace': self._format_pace(avg_pace),
            'runs_per_week': round(len(recent) / (days / 7), 1)
        }

    def close(self):
        """Close database connection"""
        self.db.close()


if __name__ == "__main__":
    # Test analyzer
    analyzer = RunAnalyzer()

    # Get recent run stats
    print("=" * 60)
    print("RECENT TRAINING SUMMARY (Last 30 Days)")
    print("=" * 60)

    stats = analyzer.get_summary_stats(days=30)
    for key, value in stats.items():
        print(f"{key.replace('_', ' ').title()}: {value}")

    # Analyze most recent run
    recent_runs = analyzer.db.get_recent_runs(limit=1)
    if recent_runs:
        print("\n" + "=" * 60)
        print("LATEST RUN ANALYSIS")
        print("=" * 60)

        latest_run_id = recent_runs[0]['id']
        analysis = analyzer.analyze_run(latest_run_id)

        print(f"\n📊 Summary:")
        for key, value in analysis['summary'].items():
            print(f"  {key.replace('_', ' ').title()}: {value}")

        print(f"\n✨ Highlights:")
        for highlight in analysis['highlights']:
            print(f"  • {highlight}")

        print(f"\n🎯 Pacing Analysis:")
        for key, value in analysis['pacing_analysis'].items():
            print(f"  {key.replace('_', ' ').title()}: {value}")

        if analysis['insights']:
            print(f"\n💡 Insights:")
            for insight in analysis['insights']:
                print(f"  • {insight}")

        if analysis['recommendations']:
            print(f"\n📋 Recommendations:")
            for rec in analysis['recommendations']:
                print(f"  • {rec}")

    analyzer.close()
