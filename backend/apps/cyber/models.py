"""MOD-404: versioned knowledge, durable jobs and expiring audit storage."""
import uuid
from datetime import timedelta

from django.db import models
from django.utils import timezone


def retention_deadline():
    return timezone.now() + timedelta(days=180)


class CyberCapacity(models.Model):
    """Single lock row serializes admission, leasing and index publication."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)


class CyberDocument(models.Model):
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=16)
    revision = models.PositiveIntegerField(default=1)
    active = models.BooleanField(default=False)
    state = models.CharField(max_length=24, default="QUEUED")
    source_date = models.DateField(null=True, blank=True)
    private_path = models.CharField(max_length=1000, blank=True)
    error_code = models.CharField(max_length=64, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class CyberChunk(models.Model):
    document = models.ForeignKey(CyberDocument, on_delete=models.CASCADE, related_name="chunks")
    revision = models.PositiveIntegerField()
    chunk_no = models.PositiveIntegerField()
    text = models.TextField()
    locator = models.CharField(max_length=100)
    embedding = models.BinaryField()
    dimension = models.PositiveIntegerField()
    model_fingerprint = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["document", "revision", "chunk_no"], name="cyber_chunk_version_unique")]


class CyberJob(models.Model):
    kind = models.CharField(max_length=16)
    object_id = models.CharField(max_length=64)
    revision = models.PositiveIntegerField(default=1)
    state = models.CharField(max_length=16, default="QUEUED")
    lease_until = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    error_code = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["state", "lease_until"], name="cyber_job_lease_idx")]


class LiveQuestions(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(expires_at__gt=timezone.now())


class CyberQuestion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE)
    question = models.TextField()
    notice_version = models.CharField(max_length=32)
    client_request_id = models.UUIDField()
    state = models.CharField(max_length=16, default="QUEUED")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=retention_deadline, db_index=True)
    objects = LiveQuestions()
    all_objects = models.Manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "client_request_id"], name="cyber_request_unique")]


class CyberEvent(models.Model):
    question = models.ForeignKey(CyberQuestion, on_delete=models.CASCADE, related_name="events")
    seq = models.PositiveIntegerField()
    type = models.CharField(max_length=16)
    payload = models.JSONField()
    emitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["question", "seq"], name="cyber_event_seq_unique")]


class CyberRisk(models.Model):
    question = models.OneToOneField(CyberQuestion, on_delete=models.CASCADE, related_name="risk")
    state = models.CharField(max_length=16, default="FAILED")
    type = models.CharField(max_length=100, blank=True)
    evidence = models.CharField(max_length=500, blank=True)
    reason = models.CharField(max_length=1000, blank=True)
    review_result = models.CharField(max_length=16, blank=True)
    review_note = models.CharField(max_length=1000, blank=True)
    reviewer = models.ForeignKey("accounts.AdminAccount", on_delete=models.SET_NULL, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)


class CyberProviderSetting(models.Model):
    """MOD-407 / IFC-422: single-row provider configuration; id fixed to 1."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    # 长字符串用 TextField：MySQL utf8mb4 下行大小上限 65535 字节，
    # 9 个大 CharField（4096/2048/1024）合计会超限（1118 Row size too large）。
    # TextField 在 MySQL 存为 off-page，不计入行大小；Python/API 层仍为字符串，契约不变。
    hosts = models.TextField(blank=True, default="")
    llm_base_url = models.TextField(blank=True, default="")
    llm_api_key = models.TextField(blank=True, default="")
    llm_model = models.CharField(max_length=128, blank=True, default="")
    embed_base_url = models.TextField(blank=True, default="")
    embed_api_key = models.TextField(blank=True, default="")
    embed_model = models.CharField(max_length=128, blank=True, default="")
    asr_base_url = models.TextField(blank=True, default="")
    asr_api_key = models.TextField(blank=True, default="")
    asr_model = models.CharField(max_length=128, blank=True, default="")
    ocr_base_url = models.TextField(blank=True, default="")
    ocr_api_key = models.TextField(blank=True, default="")
    ocr_model = models.CharField(max_length=128, blank=True, default="")
    max_file_bytes = models.IntegerField(default=10 * 1024 * 1024)
    max_chunks = models.IntegerField(default=5000)
    max_queued = models.IntegerField(default=20)
    updated_by = models.ForeignKey("accounts.AdminAccount", on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class CyberConfigAudit(models.Model):
    """MOD-407: audit trail for provider config edits and restarts."""
    actor = models.ForeignKey("accounts.AdminAccount", on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=32)
    target = models.CharField(max_length=16, blank=True, default="")
    result = models.CharField(max_length=16, default="SUCCESS")
    detail = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["action", "created_at"], name="cyber_cfg_audit_idx")]
