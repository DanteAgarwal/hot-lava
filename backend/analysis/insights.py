"""
Insight Generator - Produces human-readable messages.

Takes all analysis data and generates insights for the user.
These messages are DIRECTLY shown to users in the frontend.

Principles:
- Be clear and specific
- Be kind but honest
- Give actionable feedback
- Don't be robotic
"""
from typing import Optional

from analysis.aggregator import AggregatedStats
from analysis.detectors import (
    TensionEvent,
    FatigueData,
    PanicData,
    WeakFinger,
    BadTransition
)
from analysis.scorers import Scores


class InsightGenerator:
    """Generates human-readable insights from analysis."""
    
    @staticmethod
    def generate(
        stats: AggregatedStats,
        scores: Scores,
        tension_events: list[TensionEvent],
        fatigue_data: FatigueData,
        panic_data: PanicData,
        weak_fingers: list[WeakFinger],
        bad_transitions: list[BadTransition]
    ) -> list[str]:
        """Generate all insights for a session."""
        insights = []
        
        # Overall performance
        insights.extend(InsightGenerator._overall_insights(stats, scores))
        
        # Tension
        insights.extend(InsightGenerator._tension_insights(tension_events))
        
        # Fatigue
        insights.extend(InsightGenerator._fatigue_insights(fatigue_data))
        
        # Panic
        insights.extend(InsightGenerator._panic_insights(panic_data))
        
        # Weak fingers
        insights.extend(InsightGenerator._weak_finger_insights(weak_fingers, stats))
        
        # Bad transitions
        insights.extend(InsightGenerator._transition_insights(bad_transitions))
        
        # Encouragement if doing well
        insights.extend(InsightGenerator._encouragement(scores, stats))
        
        return insights
    
    @staticmethod
    def _overall_insights(stats: AggregatedStats, scores: Scores) -> list[str]:
        """High-level insights about the session."""
        insights = []
        
        accuracy_pct = stats.basic.accuracy * 100
        
        if accuracy_pct >= 98:
            insights.append(f"Excellent accuracy at {accuracy_pct:.1f}%.")
        elif accuracy_pct >= 95:
            insights.append(f"Good accuracy at {accuracy_pct:.1f}%.")
        elif accuracy_pct >= 90:
            insights.append(f"Decent accuracy at {accuracy_pct:.1f}%, but there's room to improve.")
        else:
            insights.append(f"Accuracy was {accuracy_pct:.1f}%. Consider slowing down to build accuracy first.")
        
        # Rhythm comment
        if scores.rhythm < 60:
            insights.append("Your typing rhythm was inconsistent. Try to find a steady, comfortable pace.")
        elif scores.rhythm >= 85:
            insights.append("Your rhythm was very consistent. Nice work maintaining a steady pace.")
        
        return insights
    
    @staticmethod
    def _tension_insights(tension_events: list[TensionEvent]) -> list[str]:
        """Insights about tension."""
        if not tension_events:
            return []
        
        insights = []
        
        for event in tension_events:
            start = int(event.start_minute)
            if event.severity > 0.7:
                insights.append(
                    f"You started rushing around minute {start}. "
                    "Remember: accuracy beats speed."
                )
            else:
                insights.append(
                    f"Some tension detected around minute {start}. "
                    "Take a breath and reset your pace."
                )
        
        return insights
    
    @staticmethod
    def _fatigue_insights(fatigue_data: FatigueData) -> list[str]:
        """Insights about fatigue."""
        if not fatigue_data.detected:
            return []
        
        insights = []
        
        if fatigue_data.onset_minute:
            onset = int(fatigue_data.onset_minute)
            insights.append(
                f"Your performance started declining around minute {onset}. "
                f"Consider shorter sessions or taking breaks."
            )
        
        if fatigue_data.error_rate_growth and fatigue_data.error_rate_growth > 0.1:
            insights.append(
                "Your error rate increased significantly as the session progressed. "
                "Fatigue may be affecting your accuracy."
            )
        
        return insights
    
    @staticmethod
    def _panic_insights(panic_data: PanicData) -> list[str]:
        """Insights about panic/overload."""
        if not panic_data.detected:
            return []
        
        insights = []
        
        if panic_data.trigger == "sudden_difficulty_spike":
            insights.append(
                "Your accuracy collapsed suddenly. This usually means the difficulty increased too quickly. "
                "Try a smaller key set to build confidence first."
            )
        elif panic_data.trigger == "sustained_low_accuracy":
            insights.append(
                "Accuracy was quite low throughout. You might be working with keys that aren't familiar yet. "
                "Consider practicing with fewer keys until they feel automatic."
            )
        
        return insights
    
    @staticmethod
    def _weak_finger_insights(weak_fingers: list[WeakFinger], stats: AggregatedStats) -> list[str]:
        """Insights about weak fingers."""
        if not weak_fingers:
            return []
        
        insights = []
        
        # Only mention the worst finger if it's genuinely weak
        worst = weak_fingers[0]
        if worst.accuracy < 0.90 and worst.keystroke_count >= 10:
            finger_name = worst.finger.replace('_', ' ')
            insights.append(
                f"Your {finger_name} finger had {worst.accuracy*100:.0f}% accuracy. "
                f"It might need some focused practice."
            )
        
        return insights
    
    @staticmethod
    def _transition_insights(bad_transitions: list[BadTransition]) -> list[str]:
        """Insights about difficult transitions."""
        if not bad_transitions:
            return []
        
        insights = []
        
        # Only mention if there's a truly difficult transition
        worst = bad_transitions[0]
        if worst.difficulty_score > 0.5 and worst.count >= 5:
            insights.append(
                f"The transition from '{worst.from_key}' to '{worst.to_key}' was difficult for you. "
                f"Slow practice can help smooth out tricky combinations."
            )
        
        return insights
    
    @staticmethod
    def _encouragement(scores: Scores, stats: AggregatedStats) -> list[str]:
        """Add encouragement if doing well."""
        insights = []
        
        # Doing well overall
        if scores.accuracy >= 97 and scores.calmness >= 80 and scores.rhythm >= 80:
            insights.append("Great session! You're maintaining accuracy while staying calm and consistent.")
        
        # High accuracy but tense
        if scores.accuracy >= 97 and scores.calmness < 70:
            insights.append("Your accuracy is excellent. Now work on staying relaxed as you type.")
        
        # Calm but lower accuracy
        if scores.calmness >= 85 and scores.accuracy < 95:
            insights.append("You're typing calmly, which is great. As you build muscle memory, accuracy will follow.")
        
        return insights