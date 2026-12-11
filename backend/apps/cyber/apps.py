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


def invalidate_rag_cache(sender, **kwargs):
    from .rag import clear_corpus_cache
    clear_corpus_cache()


class CyberConfig(AppConfig):
    name = "apps.cyber"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import conf  # Validate environment capacity bounds at startup.
        from apps.core.user_refs import register_user_reference
        from django.db.models.signals import post_delete, post_save
        from .models import CyberQuestion, CyberSession, CyberDocument, CyberChunk

        register_user_reference(CyberQuestion, "user", on_conflict="custom", handler=merge_questions)
        register_user_reference(CyberSession, 'user', on_conflict='move_all')
        for model in (CyberDocument, CyberChunk):
            post_save.connect(invalidate_rag_cache, sender=model,
                              dispatch_uid=f'cyber-rag-cache-{model.__name__}-save')
            post_delete.connect(invalidate_rag_cache, sender=model,
                                dispatch_uid=f'cyber-rag-cache-{model.__name__}-delete')
