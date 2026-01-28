"""
Example tests for the analysis engine.

The analysis engine is pure functions, so testing is straightforward.
No mocking. No database. Just input → output.
"""
import pytest
from datetime import datetime

from app.analysis.aggregator import StatsAggregator, KeystrokeData
from app.analysis.detectors import (
    TensionDetector,
    FatigueDetector,
    PanicDetector,
    WeakFingersDetector,
    BadTransitionsDetector
)
from app.analysis.scorers import Scorer


# ============================================
# AGGREGATOR TESTS
# ============================================

def test_basic_accuracy_calculation():
    """Test that accuracy is calculated correctly."""
    keystrokes = [
        KeystrokeData(
            timestamp_ms=1000.0,
            expected_key='a',
            actual_key='a',
            correct=True,
            is_backspace=False,
            delta_time_ms=None,
            position=0
        ),
        KeystrokeData(
            timestamp_ms=1200.0,
            expected_key='s',
            actual_key='s',
            correct=True,
            is_backspace=False,
            delta_time_ms=200.0,
            position=1
        ),
        KeystrokeData(
            timestamp_ms=1400.0,
            expected_key='d',
            actual_key='f',
            correct=False,
            is_backspace=False,
            delta_time_ms=200.0,
            position=2
        ),
    ]
    
    stats = StatsAggregator.aggregate(keystrokes)
    
    assert stats.basic.total_keystrokes == 3
    assert stats.basic.correct_keystrokes == 2
    assert stats.basic.error_keystrokes == 1
    assert abs(stats.basic.accuracy - 2/3) < 0.001


def test_backspaces_excluded_from_accuracy():
    """Backspaces should not count toward accuracy calculation."""
    keystrokes = [
        KeystrokeData(1000.0, 'a', 'a', True, False, None, 0),
        KeystrokeData(1200.0, 'Backspace', 'Backspace', False, True, 200.0, 1),
        KeystrokeData(1400.0, 's', 's', True, False, 200.0, 2),
    ]
    
    stats = StatsAggregator.aggregate(keystrokes)
    
    # Only 2 non-backspace keys
    assert stats.basic.accuracy == 1.0
    assert stats.basic.backspace_rate == 1/3


def test_timing_statistics():
    """Test timing calculations."""
    keystrokes = [
        KeystrokeData(1000.0, 'a', 'a', True, False, None, 0),
        KeystrokeData(1200.0, 's', 's', True, False, 200.0, 1),
        KeystrokeData(1400.0, 'd', 'd', True, False, 200.0, 2),
        KeystrokeData(1600.0, 'f', 'f', True, False, 200.0, 3),
    ]
    
    stats = StatsAggregator.aggregate(keystrokes)
    
    assert stats.timing.mean_delta_ms == 200.0
    assert stats.timing.median_delta_ms == 200.0
    assert stats.timing.std_delta_ms == 0.0  # All same


def test_per_key_statistics():
    """Test per-key aggregation."""
    keystrokes = [
        KeystrokeData(1000.0, 'a', 'a', True, False, None, 0),
        KeystrokeData(1200.0, 'a', 'a', True, False, 200.0, 1),
        KeystrokeData(1400.0, 'a', 'x', False, False, 200.0, 2),
        KeystrokeData(1600.0, 's', 's', True, False, 200.0, 3),
    ]
    
    stats = StatsAggregator.aggregate(keystrokes)
    
    # Key 'a' was attempted 3 times, correct 2 times
    assert stats.per_key['a'].count == 3
    assert stats.per_key['a'].correct_count == 2
    assert abs(stats.per_key['a'].accuracy - 2/3) < 0.001
    
    # Key 's' was perfect
    assert stats.per_key['s'].accuracy == 1.0


# ============================================
# DETECTOR TESTS
# ============================================

def test_tension_detector_finds_accuracy_drop():
    """Test that tension detector finds accuracy drops."""
    # Create a session where accuracy drops in minute 2
    # (This is a simplified test - real data would be more complex)
    
    from app.analysis.aggregator import AggregatedStats, BasicStats, TimingStats, TimeWindowStats
    
    # Mock stats with time windows showing accuracy drop
    stats = AggregatedStats(
        basic=BasicStats(100, 95, 5, 0, 0.95, 0.05, 0.0),
        timing=TimingStats(200.0, 200.0, 50.0, 100.0, 300.0, 180.0, 220.0, 280.0),
        per_key={},
        transitions=[],
        time_windows=[
            TimeWindowStats(0, 0, 20, 20, 19, 1, 0.95, 200.0),
            TimeWindowStats(1, 20, 40, 20, 16, 4, 0.80, 180.0),  # Accuracy drops, speed increases
        ],
        all_deltas=[200.0] * 40
    )
    
    events = TensionDetector.detect(stats)
    
    # Should detect tension in window 1
    assert len(events) > 0
    assert events[0].start_minute == 1.0


def test_fatigue_detector_finds_degradation():
    """Test that fatigue detector finds performance degradation."""
    from app.analysis.aggregator import AggregatedStats, BasicStats, TimingStats, TimeWindowStats
    
    # Create stats showing degradation over time
    stats = AggregatedStats(
        basic=BasicStats(100, 90, 10, 0, 0.90, 0.10, 0.0),
        timing=TimingStats(200.0, 200.0, 50.0, 100.0, 300.0, 180.0, 220.0, 280.0),
        per_key={},
        transitions=[],
        time_windows=[
            TimeWindowStats(0, 0, 30, 30, 29, 1, 0.97, 200.0),   # Early: good
            TimeWindowStats(1, 30, 60, 30, 28, 2, 0.93, 210.0),
            TimeWindowStats(2, 60, 90, 30, 27, 3, 0.90, 220.0),  # Late: worse
            TimeWindowStats(3, 90, 120, 30, 25, 5, 0.83, 230.0),
        ],
        all_deltas=[200.0] * 120
    )
    
    fatigue_data = FatigueDetector.detect(stats)
    
    assert fatigue_data.detected is True
    assert fatigue_data.error_rate_growth > 0


def test_panic_detector_finds_sudden_collapse():
    """Test panic detector finds sudden accuracy collapse."""
    from app.analysis.aggregator import AggregatedStats, BasicStats, TimingStats, TimeWindowStats
    
    stats = AggregatedStats(
        basic=BasicStats(100, 85, 15, 0, 0.85, 0.15, 0.0),
        timing=TimingStats(200.0, 200.0, 50.0, 100.0, 300.0, 180.0, 220.0, 280.0),
        per_key={},
        transitions=[],
        time_windows=[
            TimeWindowStats(0, 0, 30, 30, 29, 1, 0.97, 200.0),  # Good
            TimeWindowStats(1, 30, 60, 30, 20, 10, 0.67, 200.0),  # COLLAPSE
        ],
        all_deltas=[200.0] * 60
    )
    
    panic_data = PanicDetector.detect(stats)
    
    assert panic_data.detected is True


# ============================================
# SCORER TESTS
# ============================================

def test_calmness_scorer_perfect_session():
    """Test that perfect session gets high calmness score."""
    from app.analysis.aggregator import AggregatedStats, BasicStats, TimingStats
    
    # Perfect timing, no tension
    stats = AggregatedStats(
        basic=BasicStats(100, 98, 2, 0, 0.98, 0.02, 0.0),
        timing=TimingStats(200.0, 200.0, 10.0, 190.0, 210.0, 195.0, 205.0, 208.0),  # Low variance
        per_key={},
        transitions=[],
        time_windows=[],
        all_deltas=[200.0] * 100
    )
    
    score, factors = Scorer.calmness_score(stats, tension_events=[])
    
    # Should be very high
    assert score >= 90


def test_rhythm_scorer_consistent_timing():
    """Test that consistent timing gets high rhythm score."""
    from app.analysis.aggregator import AggregatedStats, BasicStats, TimingStats
    
    # Very consistent timing
    stats = AggregatedStats(
        basic=BasicStats(100, 98, 2, 0, 0.98, 0.02, 0.0),
        timing=TimingStats(
            mean_delta_ms=200.0,
            median_delta_ms=200.0,
            std_delta_ms=5.0,  # Very low
            min_delta_ms=195.0,
            max_delta_ms=205.0,
            p25_delta_ms=198.0,
            p75_delta_ms=202.0,
            p95_delta_ms=204.0
        ),
        per_key={},
        transitions=[],
        time_windows=[],
        all_deltas=[200.0] * 100
    )
    
    score, factors = Scorer.rhythm_score(stats)
    
    assert score >= 90


# ============================================
# INTEGRATION TEST
# ============================================

def test_full_analysis_pipeline():
    """Test the complete analysis pipeline with realistic data."""
    # Generate realistic keystroke data
    keystrokes = []
    timestamp = 1000.0
    
    # Simulate typing "asdf" repeatedly with some errors
    keys = ['a', 's', 'd', 'f']
    for i in range(100):
        key = keys[i % len(keys)]
        correct = True if i % 10 != 0 else False  # 10% error rate
        actual = key if correct else 'x'
        
        keystrokes.append(KeystrokeData(
            timestamp_ms=timestamp,
            expected_key=key,
            actual_key=actual,
            correct=correct,
            is_backspace=False,
            delta_time_ms=200.0 if i > 0 else None,
            position=i
        ))
        timestamp += 200.0
    
    # Run full pipeline
    stats = StatsAggregator.aggregate(keystrokes)
    tension_events = TensionDetector.detect(stats)
    fatigue_data = FatigueDetector.detect(stats)
    panic_data = PanicDetector.detect(stats)
    weak_fingers = WeakFingersDetector.detect(stats)
    bad_transitions = BadTransitionsDetector.detect(stats)
    
    # Verify we got results
    assert stats.basic.total_keystrokes == 100
    assert 0.85 <= stats.basic.accuracy <= 0.95  # Around 90%
    assert stats.timing.mean_delta_ms == 200.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])