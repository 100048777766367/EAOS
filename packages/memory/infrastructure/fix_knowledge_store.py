"""Append-only `.eaos/` File Store for Fix Memory, Failure Memory, Lessons & Events.

Storage layout under `<control_plane_dir>` (default: `<repo_root>/.eaos`):
  - failures/failures.jsonl
  - failures/root_causes.jsonl
  - fixes/fixes.jsonl
  - lessons/lessons.jsonl
  - events/fix_lifecycle_events.jsonl

Lazy-loaded on first read/write so routine requests that never activate memory
incur zero filesystem I/O.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from packages.memory.domain.fix_knowledge import (
    ChangeStrategy,
    ErrorSignal,
    FailureRecord,
    FixHistoryQuery,
    FixLifecycleEvent,
    FixOutcome,
    FixRecord,
    LessonCategory,
    LessonRecord,
    RootCauseRecord,
    ScoredFixMatch,
)

TModel = TypeVar("TModel", bound=BaseModel)

GENESIS_EVENT_HASH = "0" * 64
_STOP_WORDS = frozenset(
    {"the", "and", "for", "with", "from", "that", "this", "into", "error", "failed", "file", "line"}
)


def _default_control_plane_dir() -> Path:
    return Path(__file__).resolve().parents[3] / ".eaos"


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-zA-Z0-9_./:-]{3,}", text.lower())
        if tok not in _STOP_WORDS
    }


class FileFixKnowledgeStore:
    """Append-only JSONL repository for EAOS Fix Knowledge under `.eaos/`."""

    def __init__(self, control_plane_dir: Path | None = None) -> None:
        self._root = (control_plane_dir or _default_control_plane_dir()).resolve()
        self._failures_path = self._root / "failures" / "failures.jsonl"
        self._root_causes_path = self._root / "failures" / "root_causes.jsonl"
        self._fixes_path = self._root / "fixes" / "fixes.jsonl"
        self._lessons_path = self._root / "lessons" / "lessons.jsonl"
        self._events_path = self._root / "events" / "fix_lifecycle_events.jsonl"

        self._loaded = False
        self._failures: list[FailureRecord] = []
        self._root_causes: list[RootCauseRecord] = []
        self._fixes: list[FixRecord] = []
        self._lessons: list[LessonRecord] = []
        self._events: list[FixLifecycleEvent] = []
        self._counters: dict[str, int] = {}

    @property
    def control_plane_dir(self) -> Path:
        return self._root

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        self._failures = self._read_jsonl(self._failures_path, FailureRecord)
        self._root_causes = self._read_jsonl(self._root_causes_path, RootCauseRecord)
        self._fixes = self._read_jsonl(self._fixes_path, FixRecord)
        self._lessons = self._read_jsonl(self._lessons_path, LessonRecord)
        self._events = self._read_jsonl(self._events_path, FixLifecycleEvent)
        self._counters = {
            "FAIL": len(self._failures),
            "ROOT": len(self._root_causes),
            "FIX": len(self._fixes),
            "LESSON": len(self._lessons),
            "EVT": len(self._events),
        }

    @staticmethod
    def _read_jsonl(path: Path, model_cls: type[TModel]) -> list[TModel]:
        if not path.is_file():
            return []
        items: list[TModel] = []
        for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                items.append(model_cls.model_validate_json(line))
            except Exception:
                continue
        return items

    @staticmethod
    def _append_jsonl(path: Path, model: BaseModel) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fp:
            fp.write(model.model_dump_json() + "\n")

    def next_id(self, prefix: str) -> str:
        self._ensure_loaded()
        clean = prefix.strip().upper()
        next_num = self._counters.get(clean, 0) + 1
        self._counters[clean] = next_num
        day = datetime.now(UTC).strftime("%Y%m%d")
        return f"{clean}-{day}-{next_num:05d}"

    def save_failure(self, record: FailureRecord) -> FailureRecord:
        self._ensure_loaded()
        self._failures.append(record)
        self._append_jsonl(self._failures_path, record)
        return record

    def save_root_cause(self, record: RootCauseRecord) -> RootCauseRecord:
        self._ensure_loaded()
        self._root_causes.append(record)
        self._append_jsonl(self._root_causes_path, record)
        return record

    def save_fix(self, record: FixRecord) -> FixRecord:
        self._ensure_loaded()
        self._fixes.append(record)
        self._append_jsonl(self._fixes_path, record)
        return record

    def save_lesson(self, record: LessonRecord) -> LessonRecord:
        self._ensure_loaded()
        self._lessons.append(record)
        self._append_jsonl(self._lessons_path, record)
        return record

    def append_event(self, event: FixLifecycleEvent) -> FixLifecycleEvent:
        self._ensure_loaded()
        seq = len(self._events) + 1
        prev_hash = self._events[-1].event_hash if self._events else GENESIS_EVENT_HASH
        raw_token = (
            f"{seq}:{event.event_id}:{event.event_type.value}:{event.task_id}:"
            f"{event.failure_id or ''}:{event.fix_id or ''}:{event.timestamp.isoformat()}:{prev_hash}"
        )
        computed_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        chained = event.model_copy(
            update={
                "sequence": seq,
                "previous_hash": prev_hash,
                "event_hash": computed_hash,
            }
        )
        self._events.append(chained)
        self._append_jsonl(self._events_path, chained)
        return chained

    def list_failures(self) -> list[FailureRecord]:
        self._ensure_loaded()
        return list(self._failures)

    def list_root_causes(self) -> list[RootCauseRecord]:
        self._ensure_loaded()
        return list(self._root_causes)

    def list_fixes(self) -> list[FixRecord]:
        self._ensure_loaded()
        return list(self._fixes)

    def list_lessons(self) -> list[LessonRecord]:
        self._ensure_loaded()
        return list(self._lessons)

    def list_events(self, task_id: str | None = None) -> list[FixLifecycleEvent]:
        self._ensure_loaded()
        if task_id is None:
            return list(self._events)
        return [ev for ev in self._events if ev.task_id == task_id]

    def search_fixes(self, query: FixHistoryQuery) -> list[ScoredFixMatch]:
        """Score persisted fix records across all 11 structural & textual dimensions."""
        self._ensure_loaded()
        if not self._fixes:
            return []

        q_comp = query.component.strip().lower()
        q_task = query.task_id.strip().lower()
        q_ftype = query.failure_type.strip().lower()
        q_rc = query.root_cause.strip().lower()
        q_sig = query.error_signature.strip().lower()
        q_bound = query.architecture_boundary.strip().lower()
        q_file = query.file_path.strip().replace("\\", "/").lower()
        q_ep = query.runtime_endpoint.strip().lower()
        q_agent = query.agent_id.strip().lower()
        q_tech = query.technology.strip().lower()
        q_tokens = _tokenize(
            " ".join(
                part
                for part in (
                    query.error_signature,
                    query.root_cause,
                    query.failure_type,
                    query.free_text,
                    query.component,
                )
                if part
            )
        )

        scored: list[ScoredFixMatch] = []
        for fix in self._fixes:
            score = 0.0
            matched: list[str] = []

            fix_comps = [c.lower() for c in fix.affected_components]
            fix_files = [f.replace("\\", "/").lower() for f in fix.affected_files]

            if q_sig and fix.error_signature:
                f_sig = fix.error_signature.lower()
                if q_sig == f_sig:
                    score += 5.0
                    matched.append("error_signature:exact")
                elif q_sig in f_sig or f_sig in q_sig:
                    score += 3.5
                    matched.append("error_signature:partial")

            if q_ftype and fix.failure_type:
                f_type = fix.failure_type.lower()
                if q_ftype == f_type:
                    score += 3.0
                    matched.append("failure_type")
                elif q_ftype in f_type or f_type in q_ftype:
                    score += 1.5
                    matched.append("failure_type:partial")

            if q_comp and any(q_comp == c or q_comp in c or c in q_comp for c in fix_comps):
                score += 2.5
                matched.append("component")

            if q_file and any(q_file == f or q_file in f or f in q_file for f in fix_files):
                score += 2.5
                matched.append("file")

            if q_rc and fix.root_cause_summary:
                rc_overlap = _tokenize(q_rc) & _tokenize(fix.root_cause_summary)
                if rc_overlap:
                    score += min(3.5, 1.25 * len(rc_overlap))
                    matched.append("root_cause")

            if q_bound and fix.architecture_boundary and q_bound == fix.architecture_boundary.lower():
                score += 1.5
                matched.append("architecture_boundary")

            if q_ep and fix.runtime_endpoint and q_ep in fix.runtime_endpoint.lower():
                score += 2.0
                matched.append("runtime_endpoint")

            if query.strategy is not None and fix.strategy == query.strategy:
                score += 1.0
                matched.append("strategy")

            if q_task and fix.task_id.lower() == q_task:
                score += 1.5
                matched.append("task")

            if q_agent and fix.agent_id.lower() == q_agent:
                score += 0.5
                matched.append("agent")

            if q_tech and fix.technology.lower() == q_tech:
                score += 0.5
                matched.append("technology")

            if q_tokens:
                haystack = " ".join(
                    [
                        fix.problem,
                        " ".join(fix.symptoms),
                        fix.error_signature,
                        fix.failure_type,
                        fix.root_cause_summary,
                        fix.lesson,
                        fix.future_guidance,
                        " ".join(fix.affected_components),
                        " ".join(fix.affected_files),
                    ]
                )
                overlap = q_tokens & _tokenize(haystack)
                if overlap:
                    score += min(4.0, 0.75 * len(overlap))
                    if "tokens" not in matched:
                        matched.append("tokens")

            if score > 0.0:
                scored.append(
                    ScoredFixMatch(
                        fix=fix,
                        score=round(score, 3),
                        matched_dimensions=matched,
                    )
                )

        scored.sort(key=lambda m: (m.score, m.fix.timestamp), reverse=True)
        return scored[: query.limit]

    def migrate_legacy_error_history(
        self,
        *,
        legacy_json_path: Path | None = None,
        dxs_memory_jsonl_path: Path | None = None,
    ) -> int:
        """Idempotently import existing legacy error/repair records into `.eaos/`."""
        self._ensure_loaded()
        existing_sigs = {f.error_signature for f in self._fixes if f.error_signature}
        existing_tasks = {f.task_id for f in self._fixes}
        migrated = 0

        if legacy_json_path and legacy_json_path.is_file():
            try:
                raw = json.loads(legacy_json_path.read_text(encoding="utf-8"))
                entries: list[dict[str, object]] = []
                if isinstance(raw, dict):
                    entries = [v for v in raw.values() if isinstance(v, dict)]
                elif isinstance(raw, list):
                    entries = [v for v in raw if isinstance(v, dict)]

                for item in entries:
                    inc_id = str(item.get("incident_id") or item.get("error_id") or "").strip()
                    sig = str(item.get("error_signature") or item.get("error_message") or "").strip()
                    if not sig or sig in existing_sigs or (inc_id and inc_id in existing_tasks):
                        continue
                    component = sig.split("|")[0].strip() if "|" in sig else "eaos"
                    rc_text = str(item.get("root_cause_analysis") or item.get("root_cause") or sig)
                    remedy = str(item.get("remedy_method") or item.get("remediation_patch") or "")
                    verif = str(item.get("result_verification") or item.get("status") or "PASS")

                    failure_id = self.next_id("FAIL")
                    root_cause_id = self.next_id("ROOT")
                    fix_id = self.next_id("FIX")
                    task_id = inc_id or f"LEGACY-{failure_id}"

                    self.save_failure(
                        FailureRecord(
                            failure_id=failure_id,
                            task_id=task_id,
                            component=component,
                            failure_type="LegacyIncident",
                            error_signal=ErrorSignal(
                                error_type="LegacyError",
                                message=sig,
                                error_signature=sig,
                                file_path=component if component.endswith(".py") else None,
                            ),
                            symptoms=[sig],
                            affected_files=[component] if component.endswith(".py") else [],
                        )
                    )
                    self.save_root_cause(
                        RootCauseRecord(
                            root_cause_id=root_cause_id,
                            failure_id=failure_id,
                            task_id=task_id,
                            category="interface_signature_mismatch",
                            summary=rc_text,
                            component=component,
                        )
                    )
                    self.save_fix(
                        FixRecord(
                            fix_id=fix_id,
                            task_id=task_id,
                            failure_id=failure_id,
                            root_cause_id=root_cause_id,
                            problem=sig,
                            symptoms=[sig],
                            affected_components=[component],
                            affected_files=[component] if component.endswith(".py") else [],
                            error_signature=sig,
                            failure_type="LegacyIncident",
                            root_cause_summary=rc_text,
                            strategy=ChangeStrategy.PATCH,
                            why_this_strategy="Migrated verified historical resolution from legacy error_history.json",
                            successful_strategy=ChangeStrategy.PATCH,
                            changes_made=[remedy] if remedy else [],
                            verification_results={"passed": True, "summary": verif},
                            result=FixOutcome.SUCCEEDED,
                            what_worked=remedy,
                            lesson=rc_text,
                            future_guidance=remedy,
                        )
                    )
                    self.save_lesson(
                        LessonRecord(
                            lesson_id=self.next_id("LESSON"),
                            fix_id=fix_id,
                            failure_id=failure_id,
                            root_cause_id=root_cause_id,
                            task_id=task_id,
                            category=LessonCategory.CONTRACT,
                            component=component,
                            summary=rc_text,
                            future_guidance=remedy,
                        )
                    )
                    existing_sigs.add(sig)
                    existing_tasks.add(task_id)
                    migrated += 1
            except Exception:
                pass

        if dxs_memory_jsonl_path and dxs_memory_jsonl_path.is_file():
            for raw_line in dxs_memory_jsonl_path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                    rec_id = str(row.get("record_id", "")).strip()
                    marker = str(row.get("failure_marker", "")).strip()
                    if not marker or (rec_id and f"DXS-{rec_id}" in existing_tasks):
                        continue
                    passed = bool(row.get("verification_passed", False))
                    files = [str(x) for x in row.get("target_files", [])]
                    component = files[0] if files else "dxs"
                    action = str(row.get("repair_action", "PATCH"))
                    failure_id = self.next_id("FAIL")
                    root_cause_id = self.next_id("ROOT")
                    fix_id = self.next_id("FIX")
                    task_id = f"DXS-{rec_id or failure_id}"
                    outcome = FixOutcome.SUCCEEDED if passed else FixOutcome.FAILED

                    self.save_failure(
                        FailureRecord(
                            failure_id=failure_id,
                            task_id=task_id,
                            component=component,
                            failure_type=marker,
                            error_signal=ErrorSignal(
                                error_type=marker,
                                message=str(row.get("task", marker)),
                                error_signature=f"{component}:{marker}",
                            ),
                            affected_files=files,
                        )
                    )
                    self.save_root_cause(
                        RootCauseRecord(
                            root_cause_id=root_cause_id,
                            failure_id=failure_id,
                            task_id=task_id,
                            category=marker,
                            summary=f"DXS marker {marker} on {component}",
                            component=component,
                        )
                    )
                    self.save_fix(
                        FixRecord(
                            fix_id=fix_id,
                            task_id=task_id,
                            failure_id=failure_id,
                            root_cause_id=root_cause_id,
                            problem=str(row.get("task", marker)),
                            affected_components=[component],
                            affected_files=files,
                            error_signature=f"{component}:{marker}",
                            failure_type=marker,
                            root_cause_summary=f"DXS marker {marker}",
                            strategy=ChangeStrategy.PATCH,
                            why_this_strategy=f"Migrated DXS repair action '{action}'",
                            failed_strategies=[] if passed else [ChangeStrategy.PATCH],
                            successful_strategy=ChangeStrategy.PATCH if passed else None,
                            changes_made=[action],
                            verification_results={"passed": passed},
                            evidence_ids=[str(row["evidence_path"])] if row.get("evidence_path") else [],
                            result=outcome,
                            what_worked=action if passed else "",
                            what_must_not_be_repeated=[] if passed else [f"PATCH ({action}) failed for {marker}"],
                        )
                    )
                    existing_tasks.add(task_id)
                    migrated += 1
                except Exception:
                    continue

        return migrated
