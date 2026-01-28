"""
Detectors - Rule-based pattern detection.
These are the "AI" of Hot Lava.

Each detector is a pure function that takes stats and returns findings.
DETERMINISTIC. EXPLAINABLE. NO RANDOMNESS.
"""
from dataclasses import dataclass
from typing import Optional
import statistics

from analysis.aggregator import AggregatedStats, TimeWindowStats


# ============================================
# TENSION DETECTOR
# ============================================

@dataclass
class TensionEvent:
    """A detected period of tension."""
    start_minute: float
    end_minute: float
    severity: float  # 0.0 to 1.0
    indicators: list[str]  # What triggered detection


class TensionDetector:
    """
    Detects periods of tension during typing.
    
    Tension indicators:
    - Sudden increase in typing speed + accuracy drop
    - High variance in inter-key timing
    - Bursty patterns (fast bursts followed by pauses)
    """
    
    @staticmethod
    def detect(stats: AggregatedStats) -> list[TensionEvent]:
        """Detect tension events from aggregated stats."""
        if not stats.time_windows or len(stats.time_windows) < 2:
            return []
        
        events = []
        windows = stats.time_windows
        
        for i in range(1, len(windows)):
            prev_window = windows[i - 1]
            curr_window = windows[i]
            
            # Check for tension indicators
            tension_score = 0.0
            indicators = []
            
            # Indicator 1: Accuracy drops
            if prev_window.accuracy > 0.95 and curr_window.accuracy < 0.90:
                tension_score += 0.4
                indicators.append(f"accuracy_drop_{prev_window.accuracy:.2f}_to_{curr_window.accuracy:.2f}")
            
            # Indicator 2: Speed increases (delta decreases) while accuracy drops
            if (prev_window.avg_delta_ms and curr_window.avg_delta_ms and
                curr_window.avg_delta_ms < prev_window.avg_delta_ms * 0.85 and
                curr_window.accuracy < prev_window.accuracy):
                tension_score += 0.4
                indicators.append("speed_increase_with_errors")
            
            # Indicator 3: High variance in timing
            if curr_window.avg_delta_ms:
                window_start = curr_window.start_position
                window_end = curr_window.end_position
                window_deltas = [
                    d for i, d in enumerate(stats.all_deltas)
                    if window_start <= i <= window_end
                ]
                if len(window_deltas) > 5:
                    window_std = statistics.stdev(window_deltas)
                    if window_std > curr_window.avg_delta_ms * 0.5:
                        tension_score += 0.3
                        indicators.append("high_timing_variance")
            
            if tension_score >= 0.5 and indicators:
                events.append(TensionEvent(
                    start_minute=float(i),
                    end_minute=float(i + 1),
                    severity=min(tension_score, 1.0),
                    indicators=indicators
                ))
        
        # Merge consecutive tension events
        return TensionDetector._merge_consecutive_events(events)
    
    @staticmethod
    def _merge_consecutive_events(events: list[TensionEvent]) -> list[TensionEvent]:
        """Merge consecutive tension events into longer periods."""
        if not events:
            return []
        
        merged = [events[0]]
        for event in events[1:]:
            last = merged[-1]
            if event.start_minute == last.end_minute:
                # Extend the last event
                merged[-1] = TensionEvent(
                    start_minute=last.start_minute,
                    end_minute=event.end_minute,
                    severity=max(last.severity, event.severity),
                    indicators=list(set(last.indicators + event.indicators))
                )
            else:
                merged.append(event)
        
        return merged


# ============================================
# FATIGUE DETECTOR
# ============================================

@dataclass
class FatigueData:
    """Fatigue detection results."""
    detected: bool
    onset_minute: Optional[float] = None
    severity: Optional[float] = None  # 0.0 to 1.0
    error_rate_growth: Optional[float] = None
    indicators: list[str] = None


class FatigueDetector:
    """
    Detects fatigue during a session.
    
    Fatigue indicators:
    - Error rate increases over time
    - Backspace usage increases
    - Rhythm degrades (timing variance increases)
    - Speed decreases (delta increases)
    """
    
    @staticmethod
    def detect(stats: AggregatedStats) -> FatigueData:
        """Detect fatigue from aggregated stats."""
        if not stats.time_windows or len(stats.time_windows) < 3:
            return FatigueData(detected=False)
        
        windows = stats.time_windows
        
        # Look for trends over time
        early_windows = windows[:len(windows)//3]
        late_windows = windows[2*len(windows)//3:]
        
        early_error_rate = sum(w.error_keystrokes for w in early_windows) / sum(w.total_keystrokes for w in early_windows)
        late_error_rate = sum(w.error_keystrokes for w in late_windows) / sum(w.total_keystrokes for w in late_windows)
        
        error_growth = late_error_rate - early_error_rate
        
        # Detect onset point
        onset_minute = None
        for i in range(1, len(windows)):
            if windows[i].accuracy < windows[0].accuracy * 0.92:
                onset_minute = float(i)
                break
        
        # Calculate severity
        indicators = []
        severity = 0.0
        
        if error_growth > 0.05:
            severity += 0.4
            indicators.append(f"error_rate_increased_{error_growth:.2%}")
        
        if onset_minute and onset_minute < len(windows) * 0.7:
            severity += 0.3
            indicators.append(f"early_degradation_at_minute_{onset_minute:.1f}")
        
        # Check rhythm degradation
        early_deltas = [w.avg_delta_ms for w in early_windows if w.avg_delta_ms]
        late_deltas = [w.avg_delta_ms for w in late_windows if w.avg_delta_ms]
        
        if early_deltas and late_deltas:
            early_rhythm_variance = statistics.stdev(early_deltas) if len(early_deltas) > 1 else 0
            late_rhythm_variance = statistics.stdev(late_deltas) if len(late_deltas) > 1 else 0
            
            if late_rhythm_variance > early_rhythm_variance * 1.3:
                severity += 0.3
                indicators.append("rhythm_degradation")
        
        detected = severity >= 0.4
        
        return FatigueData(
            detected=detected,
            onset_minute=onset_minute if detected else None,
            severity=min(severity, 1.0) if detected else None,
            error_rate_growth=error_growth if detected else None,
            indicators=indicators if detected else []
        )


# ============================================
# PANIC DETECTOR
# ============================================

@dataclass
class PanicData:
    """Panic/cognitive overload detection."""
    detected: bool
    trigger: Optional[str] = None
    severity: Optional[float] = None
    window_minute: Optional[int] = None


class PanicDetector:
    """
    Detects panic or cognitive overload.
    
    This happens when:
    - Accuracy suddenly collapses (>10% drop in one window)
    - Rhythm completely breaks down
    - Typically triggered by new keys or increased difficulty
    """
    
    @staticmethod
    def detect(stats: AggregatedStats) -> PanicData:
        """Detect panic from aggregated stats."""
        if not stats.time_windows or len(stats.time_windows) < 2:
            return PanicData(detected=False)
        
        windows = stats.time_windows
        
        for i in range(1, len(windows)):
            prev = windows[i - 1]
            curr = windows[i]
            
            # Sudden accuracy collapse
            accuracy_drop = prev.accuracy - curr.accuracy
            
            if accuracy_drop > 0.15 and curr.accuracy < 0.85:
                return PanicData(
                    detected=True,
                    trigger="sudden_difficulty_spike",
                    severity=min(accuracy_drop * 2, 1.0),
                    window_minute=i
                )
        
        # Check overall: if session accuracy < 80%, likely panicking
        if stats.basic.accuracy < 0.80 and stats.basic.total_keystrokes > 20:
            return PanicData(
                detected=True,
                trigger="sustained_low_accuracy",
                severity=1.0 - stats.basic.accuracy,
                window_minute=None
            )
        
        return PanicData(detected=False)


# ============================================
# WEAK FINGERS DETECTOR
# ============================================

@dataclass
class WeakFinger:
    """Data about a weak finger."""
    finger: str
    accuracy: float
    avg_delta_ms: Optional[float]
    keystroke_count: int
    weakness_score: float  # 0.0 to 1.0


# Mapping of keys to fingers (QWERTY, home row position)
KEY_TO_FINGER = {
    'a': 'left_pinky', 'z': 'left_pinky', 'q': 'left_pinky', '1': 'left_pinky',
    's': 'left_ring', 'x': 'left_ring', 'w': 'left_ring', '2': 'left_ring',
    'd': 'left_middle', 'c': 'left_middle', 'e': 'left_middle', '3': 'left_middle',
    'f': 'left_index', 'v': 'left_index', 'g': 'left_index', 'b': 'left_index',
    'r': 'left_index', 't': 'left_index', '4': 'left_index', '5': 'left_index',
    'j': 'right_index', 'n': 'right_index', 'h': 'right_index', 'm': 'right_index',
    'y': 'right_index', 'u': 'right_index', '6': 'right_index', '7': 'right_index',
    'k': 'right_middle', ',': 'right_middle', 'i': 'right_middle', '8': 'right_middle',
    'l': 'right_ring', '.': 'right_ring', 'o': 'right_ring', '9': 'right_ring',
    ';': 'right_pinky', '/': 'right_pinky', 'p': 'right_pinky', '0': 'right_pinky',
    ' ': 'thumb',
}


class WeakFingersDetector:
    """
    Identifies fingers that are weaker than others.
    Groups keys by finger and compares performance.
    """
    
    @staticmethod
    def detect(stats: AggregatedStats) -> list[WeakFinger]:
        """Detect weak fingers from per-key stats."""
        if not stats.per_key:
            return []
        
        # Group stats by finger
        finger_stats = {}
        
        for key, key_stats in stats.per_key.items():
            finger = KEY_TO_FINGER.get(key.lower(), 'unknown')
            if finger == 'unknown':
                continue
            
            if finger not in finger_stats:
                finger_stats[finger] = {
                    'total_count': 0,
                    'correct_count': 0,
                    'deltas': []
                }
            
            finger_stats[finger]['total_count'] += key_stats.count
            finger_stats[finger]['correct_count'] += key_stats.correct_count
            if key_stats.avg_delta_ms:
                finger_stats[finger]['deltas'].append(key_stats.avg_delta_ms)
        
        # Calculate finger metrics
        fingers = []
        for finger, data in finger_stats.items():
            if data['total_count'] < 5:  # Skip fingers with too few samples
                continue
            
            accuracy = data['correct_count'] / data['total_count']
            avg_delta = statistics.mean(data['deltas']) if data['deltas'] else None
            
            # Weakness score: lower accuracy = higher weakness
            weakness_score = 1.0 - accuracy
            
            fingers.append(WeakFinger(
                finger=finger,
                accuracy=accuracy,
                avg_delta_ms=avg_delta,
                keystroke_count=data['total_count'],
                weakness_score=weakness_score
            ))
        
        # Return fingers sorted by weakness (worst first)
        return sorted(fingers, key=lambda f: f.weakness_score, reverse=True)[:5]


# ============================================
# BAD TRANSITIONS DETECTOR
# ============================================

@dataclass
class BadTransition:
    """Data about a difficult transition."""
    from_key: str
    to_key: str
    avg_delta_ms: Optional[float]
    error_rate: float
    count: int
    difficulty_score: float  # 0.0 to 1.0


class BadTransitionsDetector:
    """
    Identifies key transitions that are slow or error-prone.
    """
    
    @staticmethod
    def detect(stats: AggregatedStats, top_n: int = 10) -> list[BadTransition]:
        """Detect bad transitions from transition stats."""
        if not stats.transitions:
            return []
        
        bad_transitions = []
        
        for trans in stats.transitions:
            if trans.count < 3:  # Skip rare transitions
                continue
            
            # Calculate difficulty score
            # High error rate = difficult
            # Slow speed = difficult
            difficulty = trans.error_rate
            
            if trans.avg_delta_ms and stats.timing.mean_delta_ms:
                # Normalize speed: how much slower than average?
                slowness_factor = trans.avg_delta_ms / stats.timing.mean_delta_ms
                if slowness_factor > 1.5:
                    difficulty += (slowness_factor - 1.0) * 0.3
            
            if difficulty > 0.3:  # Only include genuinely difficult transitions
                bad_transitions.append(BadTransition(
                    from_key=trans.from_key,
                    to_key=trans.to_key,
                    avg_delta_ms=trans.avg_delta_ms,
                    error_rate=trans.error_rate,
                    count=trans.count,
                    difficulty_score=min(difficulty, 1.0)
                ))
        
        # Return top N worst transitions
        return sorted(bad_transitions, key=lambda t: t.difficulty_score, reverse=True)[:top_n]