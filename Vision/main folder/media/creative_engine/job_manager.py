import threading
import uuid
from typing import Dict


_jobs: Dict[str, dict] = {}
_lock = threading.Lock()
_cancelled = set()
_worker_semaphore = threading.Semaphore(2)


def create_job(kind: str, prompt: str) -> dict:
    job_id = uuid.uuid4().hex
    with _lock:
        _jobs[job_id] = {
            "job_id": job_id,
            "kind": kind,
            "prompt": prompt,
            "status": "queued",
            "progress": 0,
            "result": None,
            "error": None,
        }
    return dict(_jobs[job_id])


def update_job(job_id: str, **changes) -> dict:
    with _lock:
        job = _jobs.setdefault(job_id, {"job_id": job_id})
        job.update(changes)
        return dict(job)


def get_job(job_id: str) -> dict:
    with _lock:
        job = _jobs.get(job_id)
        return dict(job) if job else {"status": "not_found", "job_id": job_id}


def cancel_job(job_id: str) -> dict:
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return {"status": "not_found", "job_id": job_id}
        _cancelled.add(job_id)
        if job["status"] not in {"completed", "failed"}:
            job["status"] = "cancelled"
            job["error"] = "Rendering cancelled by user."
        return dict(job)


def is_cancelled(job_id: str) -> bool:
    with _lock:
        return job_id in _cancelled


def run_job(job_id: str, kind: str, prompt: dict, worker) -> None:
    def _target():
        with _worker_semaphore:
            try:
                if is_cancelled(job_id):
                    update_job(job_id, status="cancelled", error="Rendering cancelled.")
                    return
                update_job(job_id, status="processing", progress=10)
                result = worker(prompt)
                if is_cancelled(job_id):
                    update_job(job_id, status="cancelled", error="Rendering cancelled.")
                else:
                    update_job(job_id, status="completed", progress=100, result=result)
            except Exception as exc:
                update_job(job_id, status="failed", progress=100, error=str(exc)[:500])
    thread = threading.Thread(target=_target, name=f"vision-{kind}-{job_id}", daemon=True)
    thread.start()
