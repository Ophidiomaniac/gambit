"""Whether a review has a complete, published engine analysis."""
def engine_ready(run):
    if not run:
        return False
    if run.status == "complete":
        return True
    return (run.status in ("running", "coach_failed")
            and (run.settings or {}).get("phase") == "coaching"
            and run.total > 0 and run.completed >= run.total)
