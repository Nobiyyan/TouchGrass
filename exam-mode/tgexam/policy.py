"""Antarmuka usulan untuk pemblokir. Tidak mengubah proses, jaringan, atau state timer."""
from .config import domain
from .engine import State
from .storage import ExamError


def policy(state: State) -> dict:
    if state.emergency_override:
        mode = "emergency-off"
    elif state.active:
        mode = "exam-allowlist"
    else:
        mode = "focus-managed"
    return {
        "mode": mode,
        "allow_apps": list(state.allow_apps) if state.active else [],
        "allow_sites": list(state.allow_sites) if state.active else [],
    }


def decision(state: State, *, app=None, site=None) -> dict:
    if (app is None) == (site is None):
        raise ExamError("Pilih satu identifier aplikasi atau situs.")
    mode = policy(state)["mode"]
    if mode == "emergency-off":
        result = "allow"
    elif mode == "focus-managed":
        result = "defer"
    elif app is not None:
        result = "allow" if app.strip() in state.allow_apps else "deny"
    else:
        try:
            result = "allow" if domain(site, url=True) in state.allow_sites else "deny"
        except ExamError:
            result = "deny"
    return {"mode": mode, "decision": result}
