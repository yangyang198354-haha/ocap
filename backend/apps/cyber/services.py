"""MOD-409 / IFC-420,421,425: restart cyber services via whitelisted wrapper + systemd status probe.

The wrapper script /usr/local/sbin/ocap-cyber-restart is deployed on the target host
and background-delays the actual systemctl restart, so this call returns near-instantly
(ADR-407). The backend only ever passes the whitelisted argument; it never shells out
arbitrary strings.
"""
import subprocess

from apps.core.errors import ApiError

RESTART_SCRIPT = "/usr/local/sbin/ocap-cyber-restart"
RESTART_COOLDOWN_SECONDS = 30
VALID_TARGETS = ("worker", "all")


def last_restart_accepted_at():
    """Most recent ACCEPTED restart timestamp, or None (used for cooldown)."""
    from .models import CyberConfigAudit
    row = CyberConfigAudit.objects.filter(action="RESTART", result="ACCEPTED").order_by("-created_at").first()
    return row.created_at if row else None


def restart_service(target):
    """IFC-425: invoke sudo wrapper with the whitelisted target. Raises ApiError on failure."""
    if target not in VALID_TARGETS:
        raise ApiError("INVALID_TARGET", "重启目标不合法")
    try:
        completed = subprocess.run(["sudo", RESTART_SCRIPT, target], timeout=10,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ApiError("RESTART_FAILED", "重启执行失败", 500, {"error": type(exc).__name__}) from None
    if completed.returncode != 0:
        raise ApiError("RESTART_FAILED", "重启失败（退出码 " + str(completed.returncode) + "）", 500,
                       {"returncode": completed.returncode})


def service_status():
    """IFC-421: probe systemctl is-active for worker + backend; returns active booleans, never raises."""
    result = {}
    for key, unit in (("worker", "ocap-cyber-worker"), ("backend", "ocap-backend")):
        active = False
        try:
            completed = subprocess.run(["systemctl", "is-active", unit], timeout=5,
                                       capture_output=True, text=True)
            active = completed.returncode == 0 and completed.stdout.strip() == "active"
        except (OSError, subprocess.TimeoutExpired):
            active = False
        result[key] = {"active": active}
    return result
