"""Pytest wrapper ensuring the 100-announcement benchmark passes quality thresholds."""

from pathlib import Path

from tests.evaluate_benchmark import run_benchmark


def test_100_announcement_benchmark_metrics() -> None:
    dataset_file = Path(__file__).parent / "dataset" / "academic_announcements_100.json"
    metrics = run_benchmark(dataset_file)

    assert metrics["total_announcements"] == 100
    assert metrics["task_precision"] >= 0.90
    assert metrics["task_recall"] >= 0.90
    assert metrics["deadline_accuracy"] >= 0.90
    assert metrics["duplicate_precision"] >= 0.95
    assert metrics["duplicate_recall"] >= 0.90
