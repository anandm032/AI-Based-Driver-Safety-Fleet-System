"""Alcohol screening evaluation logic (pure, no I/O).

Honesty contract:
- Input is a list of raw MQ-3 vapour values in arbitrary ADC units plus the
  device's clean-air baseline. Output is a screening status, never a BAC.
- A pass requires: warm-up done, calibration recorded, enough samples, and
  the samples' spread small enough to trust. Anything short of that is
  inconclusive or not_completed - the evaluator refuses to guess.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ScreeningConfig:
    baseline_raw: float
    threshold_delta: float
    min_samples: int
    max_sample_spread: float


@dataclass
class SampleBatch:
    """Raw samples collected during one screening attempt."""

    values: list[float]
    warmup_done: bool
    calibrated: bool


@dataclass
class EvaluationResult:
    result: str  # pass | failed | inconclusive | not_completed
    raw_reading: float | None  # median of the accepted samples
    reasons: list[str]  # human-explainable, shown in the UI and stored

    @property
    def explainable(self) -> dict:
        return {"result": self.result, "raw_reading": self.raw_reading, "reasons": self.reasons}


def evaluate_batch(batch: SampleBatch, config: ScreeningConfig) -> EvaluationResult:
    reasons: list[str] = []

    if not batch.values:
        return EvaluationResult("not_completed", None, ["No sensor samples were received"])

    if not batch.warmup_done:
        reasons.append("Sensor warm-up had not completed; readings are not trustworthy")

    if len(batch.values) < config.min_samples:
        reasons.append(
            f"Only {len(batch.values)} sample(s) received; {config.min_samples} samples required"
        )

    spread = (max(batch.values) - min(batch.values)) if batch.values else 0.0
    if len(batch.values) >= 2 and spread > config.max_sample_spread:
        reasons.append(
            f"Sample spread {spread:.1f} exceeds the stability limit {config.max_sample_spread:.1f}"
        )

    if not batch.calibrated:
        reasons.append("Device has no recorded clean-air calibration (baseline)")

    # Failures dominate: a genuinely elevated reading on a ready device is a
    # 'failed' screening even if other checks also flagged.
    peak_delta = max(batch.values) - config.baseline_raw
    values_ready = batch.warmup_done and batch.calibrated
    if values_ready and len(batch.values) >= config.min_samples and spread <= config.max_sample_spread:
        values_sorted = sorted(batch.values)
        mid = len(values_sorted) // 2
        median = values_sorted[mid] if len(values_sorted) % 2 == 1 else (values_sorted[mid - 1] + values_sorted[mid]) / 2
        delta = median - config.baseline_raw
        result = "pass" if delta <= config.threshold_delta else "failed"
        reasons.append(
            f"Median reading {median:.1f} vs baseline {config.baseline_raw:.1f} "
            f"(delta {delta:+.1f}, threshold +{config.threshold_delta:.1f})"
        )
        return EvaluationResult(result, median, reasons)

    if peak_delta > config.threshold_delta:
        # Elevated even by peak: fail loudly rather than quietly passing on
        # warm-up or calibration technicalities.
        reasons.append(
            f"Peak reading {(max(batch.values)):.1f} is far above baseline "
            f"(+{peak_delta:.1f} > +{config.threshold_delta:.1f}); screening failed"
        )
        return EvaluationResult("failed", None, reasons)
    return EvaluationResult("inconclusive", None, reasons)
