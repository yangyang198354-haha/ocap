from django.apps import AppConfig
import uuid


def merge_questions(primary_id, secondary_id):
    from .models import CyberQuestion
    count = 0
    for row in CyberQuestion.all_objects.filter(user_id=secondary_id).iterator(chunk_size=100):
        if CyberQuestion.all_objects.filter(user_id=primary_id, client_request_id=row.client_request_id).exists():
            row.client_request_id = uuid.uuid4()
        row.user_id = primary_id
        row.save(update_fields=["user", "client_request_id"])
        count += 1
    return [f"cyber.CyberQuestion.user:{count}"]


class CyberConfig(AppConfig):
    name = "apps.cyber"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import conf  # Validate environment capacity bounds at startup.
        from apps.core.user_refs import register_user_reference
        from .models import CyberQuestion, CyberSession
        register_user_reference(CyberQuestion, "user", on_conflict="custom", handler=merge_questions)
        register_user_reference(CyberSession, 'user', on_conflict='move_all')
