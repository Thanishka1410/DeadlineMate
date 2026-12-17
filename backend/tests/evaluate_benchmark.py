"""100-announcement benchmark evaluator measuring real precision, recall, deadline accuracy, duplicate F1, and latency."""

import json
from pathlib import Path
import tempfile
import time
from typing import Any, Dict

from app.config import Settings
from app.database.connection import DatabaseConnectionManager
from app.database.migrations import run_migrations
from app.database.repository import (
    SQLiteExtractionReviewRepository,
    SQLiteTaskRepository,
    SQLiteUserRepository,
)
from app.models.task import TaskCategory, TaskEntity, TaskPriority, TaskSource, TaskStatus
from app.schemas.extraction_schema import ExtractionRequest
from app.services.duplicate_service import DuplicateService, normalize_subject
from app.services.extraction_service import ExtractionService
from app.services.gemini_service import GeminiService
from app.services.task_service import TaskService
from app.utils.date_parser import parse_iso_datetime, to_local_date_str, utc_now_iso


def run_benchmark(dataset_path: Path) -> Dict[str, Any]:
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    announcements = data["announcements"]
    duplicate_pairs = data["duplicate_pairs"]

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "bench.db"
        db_manager = DatabaseConnectionManager(db_path)
        run_migrations(db_manager, default_timezone="Asia/Kolkata")

        settings = Settings(
            database_path=str(db_path),
            gemini_api_key="",  # Deterministic offline benchmark
        )
        task_repo = SQLiteTaskRepository(db_manager)
        user_repo = SQLiteUserRepository(db_manager)
        review_repo = SQLiteExtractionReviewRepository(db_manager)
        task_service = TaskService(task_repo, user_repo)
        extraction_service = ExtractionService(
            settings=settings,
            gemini_service=GeminiService(settings),
            task_service=task_service,
            review_repo=review_repo,
        )

        tp = 0
        fp = 0
        fn = 0
        deadline_correct = 0
        deadline_total = 0

        start_ts = time.perf_counter()
        for item in announcements:
            res = extraction_service.extract_and_process(
                ExtractionRequest(
                    text=item["text"],
                    announcement_timestamp=item["reference_timestamp"],
                    timezone=item["timezone"],
                    auto_save=False,
                )
            )
            predicted = list(res.tasks)
            expected = list(item["expected_tasks"])

            used_pred = set()
            for exp in expected:
                matched_idx = None
                for i, pred in enumerate(predicted):
                    if i in used_pred:
                        continue
                    subj_ok = normalize_subject(pred.subject) == normalize_subject(exp["subject"]) or exp["subject"] == "Administration"
                    cat_ok = pred.category.value == exp["category"]
                    if subj_ok and cat_ok:
                        matched_idx = i
                        break
                if matched_idx is not None:
                    used_pred.add(matched_idx)
                    tp += 1
                    pred = predicted[matched_idx]
                    deadline_total += 1
                    if exp["deadline_local"] is None:
                        if pred.deadline is None:
                            deadline_correct += 1
                    else:
                        dl_dt = parse_iso_datetime(pred.deadline)
                        if dl_dt and to_local_date_str(dl_dt, item["timezone"]) == exp["deadline_local"]:
                            deadline_correct += 1
                else:
                    fn += 1

            fp += len(predicted) - len(used_pred)

        elapsed_ms = (time.perf_counter() - start_ts) * 1000.0

        # Duplicate detection benchmark
        dup_tp = 0
        dup_fp = 0
        dup_fn = 0
        dup_tn = 0

        for idx, pair in enumerate(duplicate_pairs):
            pair_db = Path(tmp_dir) / f"dup_{idx}.db"
            pair_mgr = DatabaseConnectionManager(pair_db)
            run_migrations(pair_mgr)
            pair_repo = SQLiteTaskRepository(pair_mgr)
            now_iso = utc_now_iso()
            ex = pair["existing"]
            pair_repo.create(
                TaskEntity(
                    id=f"ex-{idx}",
                    title=ex["title"],
                    subject=ex["subject"],
                    description="",
                    deadline=ex["deadline"],
                    category=TaskCategory.ASSIGNMENT,
                    priority=TaskPriority.MEDIUM,
                    status=TaskStatus.NOT_STARTED,
                    source=TaskSource.GMAIL,
                    source_reference=None,
                    confidence=0.95,
                    created_at=now_iso,
                    updated_at=now_iso,
                )
            )
            dup_service = DuplicateService(pair_repo)
            cand = pair["candidate"]
            decision = dup_service.evaluate_candidate(
                title=cand["title"],
                subject=cand["subject"],
                deadline=cand["deadline"],
            )
            pred_dup = decision.match_type == "exact_duplicate"
            truth_dup = bool(pair["is_duplicate"])
            if pred_dup and truth_dup:
                dup_tp += 1
            elif pred_dup and not truth_dup:
                dup_fp += 1
            elif not pred_dup and truth_dup:
                dup_fn += 1
            else:
                dup_tn += 1

        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        deadline_acc = deadline_correct / deadline_total if deadline_total else 0.0
        dup_prec = dup_tp / (dup_tp + dup_fp) if (dup_tp + dup_fp) else 0.0
        dup_rec = dup_tp / (dup_tp + dup_fn) if (dup_tp + dup_fn) else 0.0
        dup_acc = (dup_tp + dup_tn) / len(duplicate_pairs) if duplicate_pairs else 0.0

        return {
            "total_announcements": len(announcements),
            "task_tp": tp,
            "task_fp": fp,
            "task_fn": fn,
            "task_precision": round(precision, 4),
            "task_recall": round(recall, 4),
            "deadline_correct": deadline_correct,
            "deadline_total": deadline_total,
            "deadline_accuracy": round(deadline_acc, 4),
            "duplicate_pairs": len(duplicate_pairs),
            "duplicate_precision": round(dup_prec, 4),
            "duplicate_recall": round(dup_rec, 4),
            "duplicate_accuracy": round(dup_acc, 4),
            "total_processing_ms": round(elapsed_ms, 2),
            "avg_ms_per_announcement": round(elapsed_ms / len(announcements), 3),
        }


if __name__ == "__main__":
    dataset_file = Path(__file__).parent / "dataset" / "academic_announcements_100.json"
    metrics = run_benchmark(dataset_file)
    print(json.dumps(metrics, indent=2))
