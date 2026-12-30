"""公众号到信息公开的单向增量同步。网络请求不持有数据库行锁。"""
from collections import Counter
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.core.errors import ApiError
from apps.core.models import SystemConfig
from .media import MediaService
from .models import ContentPost, PlatformAccount, WechatArticle
from .platforms import PlatformAccountService
from .posts import PostService, _validate_doc, _validate_publishable
from .richtext import render_text
from .wechat_token import WechatTokenError
from .wx_source import PublishedFeed, SyncError, article_doc, digest, image_id

KEY = "content.wechat_sync"
DEFAULTS = {"enabled": False, "minutes": 60, "offline": False, "logs": [], "queued": False}


def _extract_item_tags(item):
    """从微信图文条目提取合集/话题标签（接口字段缺失时返回空列表）。"""
    candidates = []
    for field in ("appmsg_album_infos", "tags", "tag_infos"):
        raw = item.get(field)
        if isinstance(raw, list):
            candidates.extend(raw)
    tags = []
    for entry in candidates:
        if isinstance(entry, dict):
            value = entry.get("title") or entry.get("name") or entry.get("tag_name") or ""
        else:
            value = entry
        text = str(value).strip().lstrip("#").strip()
        if text and len(text) <= 20 and text not in tags:
            tags.append(text)
        if len(tags) >= 10:
            break
    return tags


def identity(account):
    credentials = PlatformAccountService.credentials_of(account.pk)
    if not credentials.get("appid") or not credentials.get("appsecret"):
        raise SyncError("请检查公众号凭据和加密密钥")
    return digest(credentials["appid"]), credentials


def locked_state():
    return SystemConfig.objects.select_for_update().get_or_create(key=KEY, defaults={"value": DEFAULTS.copy()})[0]


def check_run(account, run_id, *, locked=False):
    qs = SystemConfig.objects
    if locked:
        qs = qs.select_for_update()
    config = qs.get(pk=KEY)
    if (config.value.get("running") != run_id or not config.value["enabled"]
            or not PlatformAccount.objects.filter(pk=account.pk, updated_at=account.updated_at).exists()):
        raise SyncError("服务已暂停或账户配置变更")
    return config


def local_version(post):
    return digest([post.title, post.doc, post.published_at.isoformat() if post.published_at else None,
                   post.publication.get("author"), post.publication.get("cover_media_id")])


def unchanged(link, version):
    return (link and link.version == version and not link.decision and link.post
            and link.post.status == "PUBLISHED" and link.local_version == local_version(link.post))


def normalized(doc):
    return "".join(render_text(doc, include_placeholders=False).split())


def match(link, doc):
    # 同标题或同一发布时间的未关联文章先进入候选，不按标题直接覆盖。
    possible = ContentPost.objects.select_for_update().filter(
        Q(title=link.title) | Q(published_at=link.published_at),
        wechatarticle__isnull=True).order_by("pk")
    candidates = []
    exact = []
    text = normalized(doc)
    for post in possible:
        candidates.append({"id": post.pk, "title": post.title, "updated": post.updated_at.isoformat(),
                           "published": post.published_at.isoformat() if post.published_at else None})
        if (post.title == link.title and post.status == "PUBLISHED" and post.published_at
                and abs((post.published_at - link.published_at).total_seconds()) < 60
                and text and normalized(post.doc) == text and not post.revision):
            exact.append(post)
    if len(exact) == 1:
        return exact[0]
    if candidates:
        link.candidates = candidates
    return None


def apply_article(account, run_id, source, key, pos, stamp, version, item, admin):
    title = item["title"].strip()
    if not title or len(title) > 200 or not item.get("content"):
        raise SyncError("标题或正文不完整")
    created, cache = [], {}

    def resolve(url):
        return image_id(url, admin.id, created, cache)

    try:
        # 先用离线占位解析文本，疑似重复时不下载图片。
        preview = article_doc(item["content"], lambda url: "")
        with transaction.atomic():
            check_run(account, run_id, locked=True)
            link, _ = WechatArticle.objects.select_for_update().get_or_create(
                source=source, article_id=key, position=pos,
                defaults={"title": title, "published_at": stamp})
            post = link.post
            linked = post is not None
            if not linked and not link.version:
                if title != link.title or stamp != link.published_at:
                    link.decision = ""
                link.title, link.published_at = title, stamp
                if link.decision and link.decision != "new":
                    candidate = next((c for c in link.candidates if str(c["id"]) == link.decision), None)
                    if candidate:
                        post = ContentPost.objects.filter(pk=candidate["id"], updated_at=candidate["updated"],
                                                         wechatarticle__isnull=True).first()
                    if not post:
                        link.decision = ""
                if not post and link.decision != "new":
                    link.candidates = []
                    post = match(link, preview)
                    if link.candidates:
                        link.save()
                        return "pending"
            if post and post.revision:
                raise SyncError("本地有未发布修订稿，请先处理")
            expected = post.updated_at if post else None

        doc = _validate_doc(article_doc(item["content"], resolve)).doc
        cover = resolve(item["thumb_url"]) if item.get("thumb_url") else ""
        with transaction.atomic():
            check_run(account, run_id, locked=True)
            link = WechatArticle.objects.select_for_update().get(pk=link.pk)
            if post:
                post = ContentPost.objects.select_for_update().get(pk=post.pk)
                if expected != post.updated_at:
                    raise SyncError("本地文章已变更，稍后重试")
            else:
                post = ContentPost(created_by_admin_id=admin.id, created_by_label=account.display_name)
            _validate_publishable(title, doc)
            publication = dict(post.publication)
            if publication.get("cover_media_id") != cover:
                publication.pop("cover_crop", None)
            publication.update(author=item.get("author") or account.display_name, cover_media_id=cover)
            item_tags = _extract_item_tags(item)
            if item_tags:
                publication["tags"] = item_tags
            location = publication.get("location") or "未知"
            post.publication = PostService.validate_publication(publication)
            post.publication["location"] = location
            post.title, post.doc = title, doc
            post.published_at, post.status = stamp, "PUBLISHED"
            post.updated_by_admin_id = admin.id
            post.text_confirmed_hash, post.text_confirmed_at = "", None
            post.save()
            PostService._sync_media(post)
            PostService._schedule_index(post, admin)
            link.post, link.version, link.title, link.published_at = post, version, title, stamp
            link.local_version = local_version(post)
            link.candidates, link.decision, link.missed, link.withdrawn = [], "", 0, False
            link.save()
        return "updated" if linked else ("matched" if expected else "created")
    except Exception:
        if created:
            MediaService.discard([m for m in created if not m.post_links.exists()])
        raise


def reconcile(account, run_id, source, remote, admin, counts, errors):
    def check():
        check_run(account, run_id)

    catalog = remote.catalog(check)
    links = {(r.article_id, r.position): r for r in
             WechatArticle.objects.filter(source=source).select_related("post").defer("post__revision")}
    seen, deleted = set(), set()
    for key, (stamp, changed, rows) in catalog.items():
        check()
        details = None
        for pos, row in enumerate(rows):
            ident = (key, pos)
            if row.get("is_deleted") in (1, "1"):
                deleted.add(ident)
                continue
            seen.add(ident)
            link = links.get(ident)
            version = digest([stamp.isoformat(), changed, row])
            if link and (link.missed or link.withdrawn):
                with transaction.atomic():
                    check_run(account, run_id, locked=True)
                    link.missed, link.withdrawn = 0, False
                    link.save(update_fields=["missed", "withdrawn"])
            if link and not link.decision:
                if link.candidates and link.title == row.get("title") and link.published_at == stamp:
                    counts["pending"] += 1
                    continue
                if changed and unchanged(link, version):
                    counts["skipped"] += 1
                    continue
            try:
                if details is None:
                    details = remote.details(key, rows)
                item = details[pos]
                if not item.get("title") or item["title"] != row.get("title") or item.get("is_deleted") in (1, "1"):
                    raise SyncError("目录与正文不一致")
                if not changed:
                    version = digest([version, item])
                    if unchanged(link, version):
                        counts["skipped"] += 1
                        continue
                outcome = apply_article(account, run_id, source, key, pos, stamp, version, item, admin)
                counts[outcome] += 1
            except Exception as exc:
                counts["failed"] += 1
                if len(errors) < 10:
                    errors.append(str(row.get("title", ""))[:60] + " · " + safe_error(exc))
    if counts["failed"]:
        errors.append("有文章未处理完成，本轮不执行撤回下线")
        return
    with transaction.atomic():
        config = check_run(account, run_id, locked=True)
        for ident, link in links.items():
            if ident in seen:
                continue
            old_state = (link.missed, link.withdrawn)
            if ident in deleted:
                link.missed = 2
            elif not catalog:
                # 空目录可能是微信权限或数据异常，不能批量下线。
                if not link.withdrawn:
                    raise SyncError("微信返回空目录，保留本地文章，请核查权限")
            else:
                link.missed = min(2, link.missed + 1)
            if link.missed >= 2:
                if not link.withdrawn:
                    counts["withdrawn"] += 1
                link.withdrawn = True
                if config.value["offline"] and link.post_id:
                    counts["offline"] += ContentPost.objects.filter(
                        pk=link.post_id, status="PUBLISHED").update(status="OFFLINE", updated_at=timezone.now())
            if not link.withdrawn:
                counts["missing"] += 1
            if old_state != (link.missed, link.withdrawn):
                link.save(update_fields=["missed", "withdrawn"])


def safe_error(exc):
    if isinstance(exc, SyncError):
        return str(exc)
    if isinstance(exc, WechatTokenError):
        return "令牌获取失败 " + exc.code
    if isinstance(exc, ApiError):
        return "内容校验失败 " + str(exc.code)
    return type(exc).__name__ + "，请检查接口、素材及本地配置"


def tick():
    now = timezone.now()
    run_id = uuid4().hex
    with transaction.atomic():
        config = locked_state()
        state = config.value
        state["heartbeat"] = now.isoformat()
        config.save(update_fields=["value", "updated_at"])
        if not state["enabled"]:
            return
        if state.get("running"):
            if state["started"] > (now - timedelta(hours=2)).isoformat():
                return
            state["logs"].insert(0, {"at": state["started"], "status": "中断", "counts": {}, "errors": []})
        elif not state["queued"] and (state.get("next") or "") > now.isoformat():
            return
        state.update(running=run_id, started=now.isoformat(), queued=False)
        config.save()
        admin = SimpleNamespace(id=config.updated_by_admin_id, username="公众号同步")
    counts, errors = Counter(), []
    try:
        account = PlatformAccount.objects.get(pk=state["account"], platform="wechat_mp")
        source, credentials = identity(account)
        if source != state["source"] or account.auth_status != "NORMAL":
            raise SyncError("公众号已变更，请重新配置同步")
        reconcile(account, run_id, source, PublishedFeed(account, credentials), admin, counts, errors)
    except Exception as exc:
        errors.append(safe_error(exc))
    with transaction.atomic():
        config = locked_state()
        state = config.value
        if state.get("running") != run_id:
            return
        end = timezone.now()
        status = "失败" if errors else "完成"
        log = {"at": state["started"], "end": end.isoformat(), "status": status,
               "counts": dict(counts), "errors": errors}
        state.update(running="", heartbeat=end.isoformat(), logs=[log, *state["logs"][:49]],
                     next=(end + timedelta(minutes=state["minutes"])).isoformat())
        config.save()
    return log
