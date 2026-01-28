"""
Scorers - Convert analysis findings into 0-100 scores.

Each scorer is pure and deterministic.
Scores must be explainable and meaningful.
"""
from dataclasses import dataclass
from typing import Optional

from analysis.aggregator import AggregatedStats
from analysis.detectors import TensionEvent, FatigueData


@dataclass
class Scores:
    """All scores for a session."""
    accuracy: float  # 0-100 (just accuracy * 100)
    calmness: float  # 0-100
    rhythm: float    # 0-100
    fatigue: float   # 0-100 (higher = less fatigue)
    
    # Explanations
    calmness_factors: dict[str, float]
    rhythm_factors: dict[str, float]
    fatigue_factors: dict[str, float]


class CalmnesScorer:
    """
    Scores calmness based on:
    - Lack of tension events
    - Consistent rhythm
    - Low timing variance
    - Steady accuracy (not rushing)
    
    100 = perfectly calm
    0 = very tense/rushed
    """
    
    @staticmethod
    def score(
        stats: AggregatedStats,
        tension_events: list[TensionEvent]
    ) -> tuple[float, dict[str, float]]:
        """Calculate calmness score."""
        score = 100.0
        factors = {}
        
        # Factor 1: Tension events (max -40 points)
        if tension_events:
            total_tension_time = sum(e.end_minute - e.start_minute for e in tension_events)
            avg_severity = sum(e.severity for e in tension_events) / len(tension_events)
            
            tension_penalty = min(40, total_tension_time * 5 * avg_severity)
            score -= tension_penalty
            factors['tension_events'] = -tension_penalty
        
        # Factor 2: Timing variance (max -30 points)
        if stats.timing.mean_delta_ms and stats.timing.std_delta_ms:
            cv = stats.timing.std_delta_ms / stats.timing.mean_delta_ms  # Coefficient of variation
            if cv > 0.5:
                variance_penalty = min(30, (cv - 0.5) * 60)
                score -= variance_penalty
                factors['timing_variance'] = -variance_penalty
        
        # Factor 3: Extremely fast typing with errors (rushing) (max -20 points)
        if stats.timing.mean_delta_ms and stats.timing.mean_delta_ms < 150:
            if stats.basic.accuracy < 0.95:
                rushing_penalty = min(20, (0.95 - stats.basic.accuracy) * 100)
                score -= rushing_penalty
                factors['rushing'] = -rushing_penalty
        
        # Factor 4: Bursty typing (many spikes) (max -10 points)
        if stats.timing.p95_delta_ms and stats.timing.median_delta_ms:
            if stats.timing.p95_delta_ms > stats.timing.median_delta_ms * 2.5:
                burstiness_penalty = 10
                score -= burstiness_penalty
                factors['burstiness'] = -burstiness_penalty
        
        return max(0.0, min(100.0, score)), factors


class RhythmScorer:
    """
    Scores rhythm based on:
    - Consistency of inter-key timing
    - Lack of spikes
    - Smooth time-series
    
    100 = perfect metronome
    0 = completely erratic
    """
    
    @staticmethod
    def score(stats: AggregatedStats) -> tuple[float, dict[str, float]]:
        """Calculate rhythm score."""
        score = 100.0
        factors = {}
        
        if not stats.timing.mean_delta_ms:
            return 50.0, {'insufficient_data': -50.0}
        
        # Factor 1: Coefficient of variation (max -40 points)
        cv = stats.timing.std_delta_ms / stats.timing.mean_delta_ms
        if cv > 0.3:
            cv_penalty = min(40, (cv - 0.3) * 80)
            score -= cv_penalty
            factors['timing_inconsistency'] = -cv_penalty
        
        # Factor 2: Large spikes (p95 >> median) (max -30 points)
        if stats.timing.p95_delta_ms and stats.timing.median_delta_ms:
            spike_ratio = stats.timing.p95_delta_ms / stats.timing.median_delta_ms
            if spike_ratio > 2.0:
                spike_penalty = min(30, (spike_ratio - 2.0) * 15)
                score -= spike_penalty
                factors['timing_spikes'] = -spike_penalty
        
        # Factor 3: Degrading rhythm over time (max -30 points)
        if len(stats.time_windows) > 2:
            early_deltas = [w.avg_delta_ms for w in stats.time_windows[:len(stats.time_windows)//2] if w.avg_delta_ms]
            late_deltas = [w.avg_delta_ms for w in stats.time_windows[len(stats.time_windows)//2:] if w.avg_delta_ms]
            
            if early_deltas and late_deltas:
                import statistics
                early_cv = statistics.stdev(early_deltas) / statistics.mean(early_deltas) if len(early_deltas) > 1 else 0
                late_cv = statistics.stdev(late_deltas) / statistics.mean(late_deltas) if len(late_deltas) > 1 else 0
                
                if late_cv > early_cv * 1.5:
                    degradation_penalty = min(30, (late_cv - early_cv) * 50)
                    score -= degradation_penalty
                    factors['rhythm_degradation'] = -degradation_penalty
        
        return max(0.0, min(100.0, score)), factors


class FatigueScorer:
    """
    Scores fatigue resistance.
    
    100 = no fatigue, maintained performance
    0 = severe fatigue, significant degradation
    
    Note: Higher score = BETTER (less fatigue)
    """
    
    @staticmethod
    def score(
        stats: AggregatedStats,
        fatigue_data: FatigueData
    ) -> tuple[float, dict[str, float]]:
        """Calculate fatigue resistance score."""
        score = 100.0
        factors = {}
        
        if not fatigue_data.detected:
            factors['no_fatigue_detected'] = 0.0
            return score, factors
        
        # Factor 1: Severity (max -50 points)
        if fatigue_data.severity:
            severity_penalty = fatigue_data.severity * 50
            score -= severity_penalty
            factors['fatigue_severity'] = -severity_penalty
        
        # Factor 2: Early onset (max -30 points)
        if fatigue_data.onset_minute:
            session_length = len(stats.time_windows)
            if session_length > 0:
                onset_fraction = fatigue_data.onset_minute / session_length
                if onset_fraction < 0.5:  # Onset in first half
                    early_onset_penalty = (0.5 - onset_fraction) * 60
                    score -= early_onset_penalty
                    factors['early_onset'] = -early_onset_penalty
        
        # Factor 3: Error rate growth (max -20 points)
        if fatigue_data.error_rate_growth:
            error_growth_penalty = min(20, fatigue_data.error_rate_growth * 100)
            score -= error_growth_penalty
            factors['error_growth'] = -error_growth_penalty
        
        return max(0.0, min(100.0, score)), factors


class Scorer:
    """Main scorer that orchestrates all scoring."""
    
    @staticmethod
    def score_session(
        stats: AggregatedStats,
        tension_events: list[TensionEvent],
        fatigue_data: FatigueData
    ) -> Scores:
        """Score all aspects of the session."""
        
        # Accuracy is straightforward
        accuracy_score = stats.basic.accuracy * 100
        
        # Calculate component scores
        calmness, calmness_factors = CalmnesScorer.score(stats, tension_events)
        rhythm, rhythm_factors = RhythmScorer.score(stats)
        fatigue, fatigue_factors = FatigueScorer.score(stats, fatigue_data)
        
        return Scores(
            accuracy=accuracy_score,
            calmness=calmness,
            rhythm=rhythm,
            fatigue=fatigue,
            calmness_factors=calmness_factors,
            rhythm_factors=rhythm_factors,
            fatigue_factors=fatigue_factors
        )