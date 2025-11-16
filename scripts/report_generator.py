"""
Report Generator

Generates markdown reports from run analysis data
"""

from typing import Dict, Any, List
from datetime import datetime


class ReportGenerator:
    """Generate markdown reports for run analysis"""

    @staticmethod
    def generate_run_report(analysis: Dict[str, Any]) -> str:
        """
        Generate a comprehensive markdown report for a run

        Args:
            analysis: Analysis dictionary from RunAnalyzer

        Returns:
            Formatted markdown report
        """
        summary = analysis.get('summary', {})
        training_context = analysis.get('training_context', {})
        highlights = analysis.get('highlights', [])
        pacing = analysis.get('pacing_analysis', {})
        elevation = analysis.get('elevation_analysis', {})
        comparisons = analysis.get('comparisons', {})
        vo2max_analysis = analysis.get('vo2max_analysis', {})
        insights = analysis.get('insights', [])
        recommendations = analysis.get('recommendations', [])
        next_workouts = analysis.get('next_workouts', [])

        # Build report
        report = []

        # Header
        report.append("# Run Analysis Report")
        report.append(f"**Date:** {summary.get('date')} | **Type:** {summary.get('run_type', 'N/A').title()}")
        report.append("")

        # Training Context (if available)
        if training_context:
            report.append("## Training Context")

            if training_context.get('current_phase'):
                phase = training_context['current_phase']
                report.append(f"### {phase['name']} - {phase['week']}")
                report.append(f"*{phase['focus']}*")
                report.append("")
                report.append(f"- **Weekly Volume Target:** {phase['weekly_volume_target_km']}km")
                report.append(f"- **Long Run Target:** {phase['long_run_target_km']}km")

                if training_context.get('current_week_volume'):
                    week_vol = training_context['current_week_volume']
                    report.append(f"- **Current Week:** {week_vol['distance_km']}km ({week_vol['num_runs']} runs)")

                if training_context.get('race_goal'):
                    goal = training_context['race_goal']
                    report.append("")
                    report.append(f"**Goal:** {goal['race']} ({goal['weeks_until']} weeks away)")
                    if goal.get('goal_time'):
                        report.append(f"**Target Time:** {goal['goal_time']}")

                report.append("")

            if training_context.get('fitness_trend'):
                trend = training_context['fitness_trend']
                trend_emoji = "📈" if trend['trend'] == 'improving' else "📉" if trend['trend'] == 'declining' else "➡️"
                report.append(f"**Fitness Trend:** {trend_emoji} VO2 max {trend['vo2max_current']:.1f} "
                            f"({'+'if trend['vo2max_change'] > 0 else ''}{trend['vo2max_change']:.1f} in 90 days)")
                report.append("")

        # Summary
        report.append("## Summary")
        report.append(f"- **Distance:** {summary.get('distance_km', 0):.2f} km")
        report.append(f"- **Time:** {summary.get('elapsed_time', 'N/A')} (moving: {summary.get('moving_time', 'N/A')})")
        report.append(f"- **Pace:** {summary.get('avg_pace', 'N/A')}/km (moving: {summary.get('moving_pace', 'N/A')}/km)")
        report.append(f"- **Elevation:** +{summary.get('elevation_gain_m', 0):.0f}m")

        if summary.get('avg_hr'):
            report.append(f"- **Heart Rate:** {summary.get('avg_hr')} bpm avg")

        report.append("")

        # Highlights
        if highlights:
            report.append("## Highlights")
            for highlight in highlights:
                report.append(f"- {highlight}")
            report.append("")

        # VO2 Max Analysis (if available)
        if vo2max_analysis and vo2max_analysis.get('status') != 'insufficient_data':
            report.append("## Fitness & Race Predictions")
            report.append(f"**Current VO2 Max:** {vo2max_analysis['current_vo2max']:.1f}")
            report.append(f"**90-Day Trend:** {vo2max_analysis['trend'].title()} "
                        f"({'+'if vo2max_analysis['change_90_days'] > 0 else ''}{vo2max_analysis['change_90_days']:.1f})")
            report.append("")

            if vo2max_analysis.get('predicted_race_times'):
                report.append("### Predicted Race Times")
                for race, time in vo2max_analysis['predicted_race_times'].items():
                    report.append(f"- **{race.replace('_', ' ').title()}:** {time}")
                report.append("")

        # Pacing Analysis
        if pacing and pacing.get('split_consistency') != 'insufficient_data':
            report.append("## Pacing Analysis")
            report.append(f"- **Consistency:** {pacing.get('split_consistency', 'N/A').title()}")

            if pacing.get('negative_split') is not None:
                split_type = "Negative split ✓" if pacing.get('negative_split') else "Positive split"
                report.append(f"- **Split Type:** {split_type}")

                if pacing.get('fade_percentage') is not None:
                    fade = pacing.get('fade_percentage')
                    fade_str = f"{abs(fade):.1f}% {'slower' if fade > 0 else 'faster'} in second half"
                    report.append(f"- **Pace Change:** {fade_str}")

            report.append("")

        # Elevation Analysis
        if elevation and elevation.get('terrain_type'):
            report.append("## Elevation")
            report.append(f"- **Terrain:** {elevation.get('terrain_type', 'N/A').title()}")
            report.append(f"- **Total Gain:** {elevation.get('total_gain_m', 0):.0f}m")
            report.append(f"- **Average Grade:** {elevation.get('avg_grade_pct', 0):.1f}%")
            report.append("")

        # Comparisons
        if comparisons and comparisons.get('similar_runs_count'):
            report.append("## Comparison to Similar Runs")
            report.append(f"- **Similar Runs:** {comparisons.get('similar_runs_count')} recent runs")
            report.append(f"- **Average Pace (similar):** {comparisons.get('avg_pace_similar', 0):.2f} min/km")

            pace_diff = comparisons.get('pace_difference', 0)
            if pace_diff != 0:
                diff_str = f"{abs(pace_diff):.2f} min/km {'faster' if pace_diff < 0 else 'slower'}"
                report.append(f"- **Pace Difference:** {diff_str}")

            if comparisons.get('percentile'):
                report.append(f"- **Percentile:** Top {comparisons.get('percentile', 0):.0f}% of similar runs")

            report.append("")

        # Insights
        if insights:
            report.append("## Insights")
            for insight in insights:
                report.append(f"- {insight}")
            report.append("")

        # Recommendations
        if recommendations:
            report.append("## Recommendations")
            for rec in recommendations:
                report.append(f"- {rec}")
            report.append("")

        # Next Workouts
        if next_workouts:
            report.append("## Suggested Next Workouts")
            for workout in next_workouts:
                report.append(f"### {workout['day']}: {workout['type']}")
                report.append(f"{workout['description']}")
                report.append("")

        report.append("---")
        report.append("*Generated by Run Analysis Skill*")

        return "\n".join(report)

    @staticmethod
    def generate_summary_report(stats: Dict[str, Any], recent_runs: List[Dict[str, Any]] = None) -> str:
        """
        Generate a training summary report

        Args:
            stats: Summary statistics dictionary
            recent_runs: Optional list of recent runs for details

        Returns:
            Formatted markdown report
        """
        report = []

        # Header
        period = stats.get('period_days', 30)
        report.append(f"# Training Summary ({period} Days)")
        report.append("")

        # Overview
        report.append("## Overview")
        report.append(f"- **Total Runs:** {stats.get('total_runs', 0)}")
        report.append(f"- **Total Distance:** {stats.get('total_distance_km', 0):.1f} km")
        report.append(f"- **Total Time:** {stats.get('total_time', 'N/A')}")
        report.append(f"- **Average Distance:** {stats.get('avg_distance_per_run', 0):.1f} km per run")
        report.append(f"- **Average Pace:** {stats.get('avg_pace', 'N/A')}/km")
        report.append(f"- **Frequency:** {stats.get('runs_per_week', 0):.1f} runs/week")
        report.append("")

        # Recent runs table
        if recent_runs and len(recent_runs) > 0:
            report.append("## Recent Runs")
            report.append("")
            report.append("| Date | Distance | Time | Pace | Elevation |")
            report.append("|------|----------|------|------|-----------|")

            for run in recent_runs[:10]:  # Show last 10
                date = run.get('date', 'N/A')
                dist = f"{run.get('distance_km', 0):.2f} km" if run.get('distance_km') else 'N/A'
                time_sec = run.get('moving_time_sec', 0)
                time_str = f"{time_sec//60}:{time_sec%60:02d}" if time_sec else 'N/A'

                pace = run.get('moving_pace_min_per_km')
                if pace:
                    pace_min = int(pace)
                    pace_sec = int((pace - pace_min) * 60)
                    pace_str = f"{pace_min}:{pace_sec:02d}"
                else:
                    pace_str = 'N/A'

                elev = f"+{run.get('elevation_gain_m', 0):.0f}m" if run.get('elevation_gain_m') else 'N/A'

                report.append(f"| {date} | {dist} | {time_str} | {pace_str} | {elev} |")

            report.append("")

        report.append("---")
        report.append("*Generated by Run Analysis Skill*")

        return "\n".join(report)


if __name__ == "__main__":
    # Test report generation
    from run_analyzer import RunAnalyzer

    analyzer = RunAnalyzer()

    # Generate summary report
    print("=" * 60)
    print("SUMMARY REPORT")
    print("=" * 60)

    stats = analyzer.get_summary_stats(days=30)
    recent = analyzer.db.get_recent_runs(limit=10)

    summary_report = ReportGenerator.generate_summary_report(stats, recent)
    print(summary_report)

    # Generate detailed run report
    if recent:
        print("\n" + "=" * 60)
        print("LATEST RUN DETAILED REPORT")
        print("=" * 60)

        analysis = analyzer.analyze_run(recent[0]['id'])
        run_report = ReportGenerator.generate_run_report(analysis)
        print(run_report)

    analyzer.close()
