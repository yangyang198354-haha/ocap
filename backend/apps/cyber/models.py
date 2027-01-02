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


class CyberFolder(models.Model):
    """MOD-465: knowledge-base folder tree (adjacency list); NULL parent = root.

    All writes must go through apps.cyber.kb_folders so sibling naming,
    cycle and version checks stay serialized by capacity_lock().
    """
    # Empty scope preserves pre-existing shared directories.
    scope = models.CharField(max_length=16, blank=True, default="")
    name = models.CharField(max_length=200)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["parent", "name"], name="cyber_folder_sibling_unique"),
        ]


def valid_period(prefix=''):
    today = timezone.localdate()
    q = models.Q
    return ((q(**{prefix+'valid_from__isnull': True}) | q(**{prefix+'valid_from__lte': today})) &
            (q(**{prefix+'valid_until__isnull': True}) | q(**{prefix+'valid_until__gte': today})))


def library_filter(kind, prefix=''):
    # Use a subquery to keep one result per document / chunk, even for shared originals.
    extras = CyberLibraryLink.objects.filter(kind=kind).values('document_id')
    return models.Q(**{prefix+'kind': kind}) | models.Q(**{prefix+'pk__in': extras})


class CyberDocument(models.Model):
    slicing = models.JSONField(default=dict, blank=True)
    reviewed_digest = models.CharField(max_length=64, blank=True, default='')

    def locations(self):
        return {self.kind: self.folder_id, **{link.kind: link.folder_id for link in self.links.all()}}

    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)

    @property
    def validity(self):
        today = timezone.localdate()
        if self.valid_from and self.valid_from > today:
            return 'FUTURE'
        if self.valid_until and self.valid_until < today:
            return 'EXPIRED'
        return 'CURRENT'

    paused = models.BooleanField(default=False)
    trash_state = models.CharField(max_length=24, blank=True, default="")
    trashed_at = models.DateTimeField(null=True, blank=True)
    edition = models.CharField(max_length=60, blank=True, default="")
    note = models.CharField(max_length=500, blank=True, default="")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=16)
    revision = models.PositiveIntegerField(default=1)
    active = models.BooleanField(default=False)
    state = models.CharField(max_length=24, default="QUEUED")
    source_date = models.DateField(null=True, blank=True)
    private_path = models.CharField(max_length=1000, blank=True)
    error_code = models.CharField(max_length=64, null=True, blank=True)
    folder = models.ForeignKey(CyberFolder, null=True, blank=True, on_delete=models.PROTECT, related_name="documents")
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class CyberLibraryLink(models.Model):
    document = models.ForeignKey(CyberDocument, related_name='links', on_delete=models.CASCADE)
    kind = models.CharField(max_length=16)
    folder = models.ForeignKey(CyberFolder, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['document', 'kind'], name='cyber_extra_library')]


class CyberSource(models.Model):
    document = models.ForeignKey(CyberDocument, related_name='sources', on_delete=models.CASCADE)
    revision = models.PositiveIntegerField()
    pages = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['document', 'revision'], name='cyber_source_revision')]


class CyberOriginal(models.Model):
    document = models.ForeignKey(CyberDocument, related_name='originals', on_delete=models.CASCADE)
    revision = models.PositiveIntegerField()
    private_path = models.CharField(max_length=1000)
    edition = models.CharField(max_length=60, blank=True)
    source_date = models.DateField(null=True)
    archived_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['document', 'revision'], name='cyber_original_revision')]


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


class CyberSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    title = models.CharField(max_length=50, blank=True, default='')
    hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['user', 'created_at'], name='cyber_session_user_idx')]


class CyberQuestion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE)
    question = models.TextField()
    notice_version = models.CharField(max_length=32)
    client_request_id = models.UUIDField()
    state = models.CharField(max_length=16, default="QUEUED")
    session = models.ForeignKey(CyberSession, null=True, on_delete=models.CASCADE)
    outcome = models.CharField(max_length=24, null=True)
    context = models.JSONField(default=dict)
    orchestration = models.JSONField(default=dict)
    deadline_at = models.DateTimeField(null=True)
    budget = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=retention_deadline, db_index=True)
    objects = LiveQuestions()
    all_objects = models.Manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "client_request_id"], name="cyber_request_unique")]
        indexes = [models.Index(fields=['session', 'created_at'], name='cyber_question_session_idx')]


class CyberLabRun(models.Model):
    question = models.OneToOneField(CyberQuestion, on_delete=models.CASCADE, primary_key=True)
    admin = models.ForeignKey('accounts.AdminAccount', on_delete=models.CASCADE)
    mode = models.CharField(max_length=12)
    kind = models.CharField(max_length=10, blank=True)
    retrieval = models.JSONField(default=list)


class CyberBenchmark(models.Model):
    query = models.CharField(max_length=500)
    kind = models.CharField(max_length=10)
    # Keep the expected identity and title after a purge, without blocking deletion.
    target = models.PositiveBigIntegerField(db_index=True)
    title = models.CharField(max_length=200)
    result = models.JSONField(default=dict)
    previous_rank = models.IntegerField(null=True)
    checked_at = models.DateTimeField(null=True)
    version = models.PositiveIntegerField(default=1)
    archived = models.BooleanField(default=False)


class CyberLabDecision(models.Model):
    target = models.PositiveBigIntegerField()
    kind = models.CharField(max_length=10)
    action = models.CharField(max_length=12)
    version = models.PositiveIntegerField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['target', 'kind', 'action'], name='cyber_lab_decision')]


class CyberEvent(models.Model):
    question = models.ForeignKey(CyberQuestion, on_delete=models.CASCADE, related_name="events")
    seq = models.PositiveIntegerField()
    type = models.CharField(max_length=16)
    payload = models.JSONField()
    emitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["question", "seq"], name="cyber_event_seq_unique")]


class CyberTrace(models.Model):
    details = models.JSONField(default=dict)
    question = models.ForeignKey(CyberQuestion, on_delete=models.CASCADE, related_name='traces')
    stage = models.CharField(max_length=24)
    expert = models.CharField(max_length=24, null=True)
    tool = models.CharField(max_length=32, null=True)
    hit_count = models.PositiveIntegerField(default=0)
    elapsed_ms = models.PositiveIntegerField(default=0)
    model = models.CharField(max_length=128, default='')
    prompt_version = models.CharField(max_length=32, default='cyber-v2-1')
    error_code = models.CharField(max_length=64, null=True)
    # [DEVIATION: IFC-441/445] Bounded numeric retrieval metrics complete the diagnostic contract.
    metrics = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['question', 'created_at'], name='cyber_trace_question_idx')]

    def clean(self):
        import math
        from django.core.exceptions import ValidationError
        from .observability import diagnostic_details
        if not isinstance(self.details,dict) or (self.details and diagnostic_details(self.details)!=self.details):
            raise ValidationError('INVALID_TRACE_DETAILS')
        if not isinstance(self.metrics, list) or len(self.metrics) > 5:
            raise ValidationError('INVALID_TRACE_METRICS')
        for metric in self.metrics:
            if not isinstance(metric, dict) or set(metric) != {'cosine', 'coverage'}:
                raise ValidationError('INVALID_TRACE_METRICS')
            if any(type(value) not in (int, float) or not math.isfinite(value) for value in metric.values()) or not -1.000001 <= metric['cosine'] <= 1.000001 or not 0 <= metric['coverage'] <= 1:
                raise ValidationError('INVALID_TRACE_METRICS')
    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)


class CyberAuditCheckpoint(models.Model):
    question = models.ForeignKey(CyberQuestion, on_delete=models.CASCADE, related_name='audit_checkpoints')
    attempt = models.PositiveSmallIntegerField(default=1)
    batches = models.JSONField(default=dict)
    snapshot = models.JSONField(default=dict)
    diagnostics = models.JSONField(default=list)
    trace_count = models.PositiveIntegerField(default=0)
    trace_digest = models.CharField(max_length=64, default='', blank=True)
    ordinal = models.PositiveIntegerField(default=0)
    state = models.CharField(max_length=16, default='RUNNING')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['question', 'attempt'], name='cyber_audit_attempt_unique')]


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
    chat_provider = models.CharField(max_length=16, default="doubao", choices=[("doubao", "豆包"), ("deepseek", "DeepSeek")])
    deepseek_api_key = models.TextField(blank=True, default="")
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


class CyberFeatureSetting(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    enabled = models.BooleanField(default=True)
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
