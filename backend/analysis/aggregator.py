"""
Statistics Aggregator.
PURE FUNCTIONS. DETERMINISTIC. TESTABLE.

Takes raw keystroke data and computes statistics.
No database access. No side effects. Pure math.
"""
from dataclasses import dataclass
from typing import Optional
import statistics
from collections import defaultdict


@dataclass
class KeystrokeData:
    """Single keystroke for analysis."""
    timestamp_ms: float  # Unix timestamp in milliseconds
    expected_key: str
    actual_key: str
    correct: bool
    is_backspace: bool
    delta_time_ms: Optional[float]
    position: int


@dataclass
class BasicStats:
    """Core statistics from keystroke data."""
    total_keystrokes: int
    correct_keystrokes: int
    error_keystrokes: int
    backspace_keystrokes: int
    
    accuracy: float  # 0.0 to 1.0
    error_rate: float
    backspace_rate: float


@dataclass
class TimingStats:
    """Timing-related statistics."""
    mean_delta_ms: Optional[float]
    median_delta_ms: Optional[float]
    std_delta_ms: Optional[float]
    min_delta_ms: Optional[float]
    max_delta_ms: Optional[float]
    
    # Percentiles
    p25_delta_ms: Optional[float]
    p75_delta_ms: Optional[float]
    p95_delta_ms: Optional[float]


@dataclass
class PerKeyStats:
    """Statistics for a single key."""
    key: str
    count: int
    correct_count: int
    error_count: int
    accuracy: float
    avg_delta_ms: Optional[float]


@dataclass
class TransitionStats:
    """Statistics for a key transition (from_key → to_key)."""
    from_key: str
    to_key: str
    count: int
    avg_delta_ms: Optional[float]
    std_delta_ms: Optional[float]
    error_count: int
    error_rate: float


@dataclass
class TimeWindowStats:
    """Statistics for a time window (e.g., per minute)."""
    window_number: int  # 0-indexed
    start_position: int
    end_position: int
    
    total_keystrokes: int
    correct_keystrokes: int
    error_keystrokes: int
    
    accuracy: float
    avg_delta_ms: Optional[float]


@dataclass
class AggregatedStats:
    """Complete aggregated statistics."""
    basic: BasicStats
    timing: TimingStats
    per_key: dict[str, PerKeyStats]  # key -> stats
    transitions: list[TransitionStats]
    time_windows: list[TimeWindowStats]  # Per-minute breakdown
    
    # Raw deltas for further analysis
    all_deltas: list[float]


class StatsAggregator:
    """
    Aggregates keystroke data into statistics.
    PURE FUNCTIONS ONLY.
    """
    
    @staticmethod
    def aggregate(keystrokes: list[KeystrokeData]) -> AggregatedStats:
        """
        Main aggregation function.
        Takes raw keystroke data and returns all statistics.
        """
        if not keystrokes:
            return StatsAggregator._empty_stats()
        
        basic = StatsAggregator._compute_basic_stats(keystrokes)
        timing = StatsAggregator._compute_timing_stats(keystrokes)
        per_key = StatsAggregator._compute_per_key_stats(keystrokes)
        transitions = StatsAggregator._compute_transition_stats(keystrokes)
        time_windows = StatsAggregator._compute_time_windows(keystrokes)
        
        all_deltas = [
            ks.delta_time_ms
            for ks in keystrokes
            if ks.delta_time_ms is not None and not ks.is_backspace
        ]
        
        return AggregatedStats(
            basic=basic,
            timing=timing,
            per_key=per_key,
            transitions=transitions,
            time_windows=time_windows,
            all_deltas=all_deltas
        )
    
    @staticmethod
    def _empty_stats() -> AggregatedStats:
        """Return empty stats for edge case of no keystrokes."""
        return AggregatedStats(
            basic=BasicStats(0, 0, 0, 0, 0.0, 0.0, 0.0),
            timing=TimingStats(None, None, None, None, None, None, None, None),
            per_key={},
            transitions=[],
            time_windows=[],
            all_deltas=[]
        )
    
    @staticmethod
    def _compute_basic_stats(keystrokes: list[KeystrokeData]) -> BasicStats:
        """Compute basic counting statistics."""
        total = len(keystrokes)
        correct = sum(1 for ks in keystrokes if ks.correct and not ks.is_backspace)
        errors = sum(1 for ks in keystrokes if not ks.correct and not ks.is_backspace)
        backspaces = sum(1 for ks in keystrokes if ks.is_backspace)
        
        # Accuracy excludes backspaces
        non_backspace_total = total - backspaces
        accuracy = correct / non_backspace_total if non_backspace_total > 0 else 0.0
        error_rate = errors / non_backspace_total if non_backspace_total > 0 else 0.0
        backspace_rate = backspaces / total if total > 0 else 0.0
        
        return BasicStats(
            total_keystrokes=total,
            correct_keystrokes=correct,
            error_keystrokes=errors,
            backspace_keystrokes=backspaces,
            accuracy=accuracy,
            error_rate=error_rate,
            backspace_rate=backspace_rate
        )
    
    @staticmethod
    def _compute_timing_stats(keystrokes: list[KeystrokeData]) -> TimingStats:
        """Compute timing statistics."""
        # Filter out backspaces and None deltas
        deltas = [
            ks.delta_time_ms
            for ks in keystrokes
            if ks.delta_time_ms is not None and not ks.is_backspace
        ]
        
        if not deltas:
            return TimingStats(None, None, None, None, None, None, None, None)
        
        sorted_deltas = sorted(deltas)
        
        return TimingStats(
            mean_delta_ms=statistics.mean(deltas),
            median_delta_ms=statistics.median(deltas),
            std_delta_ms=statistics.stdev(deltas) if len(deltas) > 1 else 0.0,
            min_delta_ms=min(deltas),
            max_delta_ms=max(deltas),
            p25_delta_ms=StatsAggregator._percentile(sorted_deltas, 25),
            p75_delta_ms=StatsAggregator._percentile(sorted_deltas, 75),
            p95_delta_ms=StatsAggregator._percentile(sorted_deltas, 95)
        )
    
    @staticmethod
    def _percentile(sorted_values: list[float], percentile: int) -> float:
        """Calculate percentile from sorted values."""
        if not sorted_values:
            return 0.0
        index = int(len(sorted_values) * percentile / 100)
        return sorted_values[min(index, len(sorted_values) - 1)]
    
    @staticmethod
    def _compute_per_key_stats(keystrokes: list[KeystrokeData]) -> dict[str, PerKeyStats]:
        """Compute statistics per key."""
        key_data: dict[str, list[KeystrokeData]] = defaultdict(list)
        
        # Group by expected key, exclude backspaces
        for ks in keystrokes:
            if not ks.is_backspace:
                key_data[ks.expected_key].append(ks)
        
        result = {}
        for key, key_strokes in key_data.items():
            count = len(key_strokes)
            correct = sum(1 for ks in key_strokes if ks.correct)
            errors = count - correct
            accuracy = correct / count if count > 0 else 0.0
            
            deltas = [ks.delta_time_ms for ks in key_strokes if ks.delta_time_ms is not None]
            avg_delta = statistics.mean(deltas) if deltas else None
            
            result[key] = PerKeyStats(
                key=key,
                count=count,
                correct_count=correct,
                error_count=errors,
                accuracy=accuracy,
                avg_delta_ms=avg_delta
            )
        
        return result
    
    @staticmethod
    def _compute_transition_stats(keystrokes: list[KeystrokeData]) -> list[TransitionStats]:
        """Compute statistics for key transitions."""
        if len(keystrokes) < 2:
            return []
        
        transition_data: dict[tuple[str, str], list[KeystrokeData]] = defaultdict(list)
        
        # Build transitions (exclude backspaces)
        non_backspace_keys = [ks for ks in keystrokes if not ks.is_backspace]
        
        for i in range(1, len(non_backspace_keys)):
            prev_key = non_backspace_keys[i - 1].expected_key
            curr_key = non_backspace_keys[i].expected_key
            transition_data[(prev_key, curr_key)].append(non_backspace_keys[i])
        
        result = []
        for (from_key, to_key), trans_keystrokes in transition_data.items():
            count = len(trans_keystrokes)
            errors = sum(1 for ks in trans_keystrokes if not ks.correct)
            error_rate = errors / count if count > 0 else 0.0
            
            deltas = [ks.delta_time_ms for ks in trans_keystrokes if ks.delta_time_ms is not None]
            avg_delta = statistics.mean(deltas) if deltas else None
            std_delta = statistics.stdev(deltas) if len(deltas) > 1 else None
            
            result.append(TransitionStats(
                from_key=from_key,
                to_key=to_key,
                count=count,
                avg_delta_ms=avg_delta,
                std_delta_ms=std_delta,
                error_count=errors,
                error_rate=error_rate
            ))
        
        return result
    
    @staticmethod
    def _compute_time_windows(
        keystrokes: list[KeystrokeData],
        window_size_ms: float = 60_000  # 1 minute
    ) -> list[TimeWindowStats]:
        """
        Break session into time windows and compute stats per window.
        Useful for detecting fatigue and performance changes over time.
        """
        if not keystrokes:
            return []
        
        # Get time range
        start_time = keystrokes[0].timestamp_ms
        end_time = keystrokes[-1].timestamp_ms
        duration_ms = end_time - start_time
        
        num_windows = max(1, int(duration_ms / window_size_ms) + 1)
        
        windows = []
        for window_idx in range(num_windows):
            window_start_ms = start_time + (window_idx * window_size_ms)
            window_end_ms = window_start_ms + window_size_ms
            
            # Filter keystrokes in this window
            window_keystrokes = [
                ks for ks in keystrokes
                if window_start_ms <= ks.timestamp_ms < window_end_ms
                and not ks.is_backspace
            ]
            
            if not window_keystrokes:
                continue
            
            total = len(window_keystrokes)
            correct = sum(1 for ks in window_keystrokes if ks.correct)
            errors = total - correct
            accuracy = correct / total if total > 0 else 0.0
            
            deltas = [ks.delta_time_ms for ks in window_keystrokes if ks.delta_time_ms is not None]
            avg_delta = statistics.mean(deltas) if deltas else None
            
            windows.append(TimeWindowStats(
                window_number=window_idx,
                start_position=window_keystrokes[0].position,
                end_position=window_keystrokes[-1].position,
                total_keystrokes=total,
                correct_keystrokes=correct,
                error_keystrokes=errors,
                accuracy=accuracy,
                avg_delta_ms=avg_delta
            ))
        
        return windows