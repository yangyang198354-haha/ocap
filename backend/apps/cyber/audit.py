"""MOD-402 / IFC-413: separate probabilistic risk inference, never a skill."""
from . import prompts
import json

from .models import CyberRisk
from .providers import chat


def analyse_risk(question, answer):
    try:
        result = json.loads(chat([
            {"role": "system", "content": prompts.RISK},
            {"role": "user", "content": json.dumps({"question": question, "answer": answer}, ensure_ascii=False)}]))
        if result["state"] not in ("SUSPECTED", "NO_SIGNAL") or not all(isinstance(result.get(k), str) for k in ("type", "evidence", "reason")):
            raise ValueError()
        if len(result["type"]) > 100 or len(result["evidence"]) > 500 or len(result["reason"]) > 1000 or result["evidence"] not in question:
            raise ValueError()
        if result["state"] == "SUSPECTED" and not result["evidence"]:
            raise ValueError()
        return {key: result[key] for key in ("state", "type", "evidence", "reason")}
    except Exception:
        return {"state": "FAILED", "type": "", "evidence": "", "reason": "风险识别未完成"}


def record_config_audit(actor, action, target="", result="SUCCESS", detail=""):
    """MOD-407/408/409: append a CyberConfigAudit row (config edit or restart)."""
    from .models import CyberConfigAudit
    return CyberConfigAudit.objects.create(actor=actor, action=action, target=target, result=result, detail=detail)
