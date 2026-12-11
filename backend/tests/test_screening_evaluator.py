"""Screening evaluator unit tests (pure logic, executed without deps) plus
API-level device evaluation using the simulator."""

from app.services.screening_evaluator import SampleBatch, ScreeningConfig, evaluate_batch


CONFIG = ScreeningConfig(
    baseline_raw=100.0, threshold_delta=60.0, min_samples=5, max_sample_spread=45.0
)


def test_clean_pass():
    batch = SampleBatch(values=[102, 104, 103, 101, 103], warmup_done=True, calibrated=True)
    result = evaluate_batch(batch, CONFIG)
    assert result.result == "pass"
    assert result.raw_reading is not None
    assert any("threshold" in r for r in result.reasons)


def test_elevated_reading_fails():
    batch = SampleBatch(values=[180, 185, 182, 184, 183], warmup_done=True, calibrated=True)
    result = evaluate_batch(batch, CONFIG)
    assert result.result == "failed"


def test_missing_samples_inconclusive():
    batch = SampleBatch(values=[102, 103], warmup_done=True, calibrated=True)
    result = evaluate_batch(batch, CONFIG)
    assert result.result == "inconclusive"
    assert any("samples" in r for r in result.reasons)


def test_no_samples_not_completed():
    batch = SampleBatch(values=[], warmup_done=True, calibrated=True)
    result = evaluate_batch(batch, CONFIG)
    assert result.result == "not_completed"


def test_unstable_samples_inconclusive():
    """Unstable samples with no elevated reading: inconclusive, never a pass."""
    batch = SampleBatch(values=[102, 148, 102, 104, 103], warmup_done=True, calibrated=True)
    result = evaluate_batch(batch, CONFIG)
    assert result.result == "inconclusive"
    assert any("spread" in r for r in result.reasons)


def test_unstable_but_clean_peak_not_failed():
    """Unstable samples whose peak is not elevated: inconclusive, not failed."""
    batch = SampleBatch(values=[102, 150, 102, 104, 103], warmup_done=True, calibrated=True)
    result = evaluate_batch(batch, CONFIG)
    assert result.result == "inconclusive"


def test_uncalibrated_cannot_pass():
    batch = SampleBatch(values=[102, 104, 103, 101, 103], warmup_done=True, calibrated=False)
    result = evaluate_batch(batch, CONFIG)
    assert result.result != "pass"


def test_not_warmed_cannot_pass():
    batch = SampleBatch(values=[102, 104, 103, 101, 103], warmup_done=False, calibrated=True)
    result = evaluate_batch(batch, CONFIG)
    assert result.result != "pass"


def test_elevated_but_unready_is_failed_not_pass():
    """A high reading on an unready device fails loudly - never silently passes."""
    batch = SampleBatch(values=[300, 310, 305, 295, 308], warmup_done=False, calibrated=False)
    result = evaluate_batch(batch, CONFIG)
    assert result.result == "failed"
