"""MOD-057：任务处理器装配。"""
from .ai_jobs import ImageJobHandler, TextJobHandler, VideoJobHandler
from .drafts import DraftPushHandler
from .jobs import Done, Fail, JobService
from .models import ContentJob
from .search_index import SearchIndexService


class PostIndexJobHandler:
    kind = "POST_INDEX"
    idempotent = True

    def run(self, ctx):
        try:
            post_id = int(ctx.job.payload.get("post_id"))
        except (TypeError, ValueError):
            return Fail("INVALID_PAYLOAD", "缺少文章编号")
        return Done(SearchIndexService.index_post(post_id, draft=ctx.job.payload.get("draft") is True))

    def on_interrupted(self, job: ContentJob) -> None:
        pass


def register_all_handlers() -> None:
    for handler in (TextJobHandler(), ImageJobHandler(), VideoJobHandler(), DraftPushHandler(),
                    PostIndexJobHandler()):
        JobService.register_handler(handler)
