from tests.cyber_contract_helpers import response as expert_response
import json
from datetime import timedelta
from unittest.mock import patch
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from apps.content.models import ContentPost, ContentPostMedia, ContentPostSearch, MediaItem, MediaText
from apps.cyber import providers
from apps.cyber.skills import query_skill, business_source, validate_sources
from apps.cyber.context import merge_sources
from apps.cyber.performance import validate_snapshot
from tests.e2e import test_cyber_journeys as helpers


class PublicOCRTests(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention = None
    test_tc_e2e_002_no_evidence_partial_provider_failure = None
    test_tc_e2e_003_voice_cancel_risk_then_text = None
    test_tc_e2e_004_replace_delete_and_new_question = None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed = None

    def order(self, **kwargs):
        image = MediaItem.objects.create(media_type='IMAGE', source='UPLOAD', state='SAVED', sha256='a'*64,
            storage_path='private/test-order.png', created_by_admin_id=self.admin.pk)
        text = '成华区住房建设和交通运输局\n责令限期退出物业服务区域决定书\n中房集团成都物业有限公司：限期退出示例小区三期。落款2026年1月30日。'
        cache = MediaText.objects.create(media=image, sha256=image.sha256, text=text, state='READY')
        doc = {'type':'doc','content':[{'type':'image','attrs':{'mediaId':str(image.pk)}}]}
        post = ContentPost.objects.create(title='关于《责令限期退出物业服务区域决定书》的情况更新', doc=doc,
            status='PUBLISHED', published_at=timezone.now()-timedelta(days=300), created_by_admin_id=self.admin.pk, **kwargs)
        ContentPostMedia.objects.create(post=post, media=image)
        ContentPostSearch.objects.create(post=post, ocr_text=text, image_count=1, ocr_ready=1, ocr_state='COMPLETE')
        return post, image, cache

    def search(self):
        return query_skill(self.user, 'public_info', '中房物业', limit=4, exact_subject=True,
            evidence_query='中房物业拒不退场是否违法')

    def test_recent_committee_publications_use_only_current_visible_titles(self):
        for title, age, status in [('业主委员会工作公示', 1, 'PUBLISHED'),
                                   ('业主委员会过期公示', 200, 'PUBLISHED'),
                                   ('业主委员会未发布公示', 1, 'DRAFT')]:
            ContentPost.objects.create(title=title, status=status, published_at=timezone.now()-timedelta(days=age),
                created_by_admin_id=self.admin.pk, doc={'type':'doc','content':[{'type':'paragraph',
                'content':[{'type':'text','text':'业委会拟开展工作，尚未完成。'}]}]})
        with patch.object(providers, 'chat_stream', side_effect=AssertionError('unexpected generation')):
            frames = self.process_and_stream(self.ask('最近业委会做了哪些事？'))
        answer = ''.join(e['data']['text'] for e in frames if e['type']=='delta')
        self.assertIn('发布《业主委员会工作公示》', answer)
        self.assertNotIn('过期公示', answer)
        self.assertNotIn('未发布公示', answer)

    def test_committee_timeline_uses_titles_before_budget(self):
        self.check_timeline(9)

    def test_committee_timeline_reports_overflow(self):
        self.check_timeline(17)

    def check_timeline(self,count):
        for i in range(count):
            ContentPost.objects.create(title=f'业委会工作记录{i}', status='PUBLISHED',
                published_at=timezone.now()-timedelta(days=i+1), created_by_admin_id=self.admin.pk,
                doc={'type':'doc','content':[{'type':'paragraph','content':[
                    {'type':'text','text':'公告正文'*600}]}]})
        q = self.ask('最近业委会做了哪些事？')
        frames = self.process_and_stream(q)
        answer = ''.join(e['data']['text'] for e in frames if e['type']=='delta')
        q.refresh_from_db()
        self.assertEqual(len(q.events.get(type='sources').payload['sources']),min(count,16))
        self.assertIn('工作记录8》',answer)
        self.assertNotIn('公告正文',answer)
        self.assertEqual(q.orchestration['tasks'][0]['result_contract']['status'],
                         'complete' if count==9 else 'partial')

    def test_old_ocr_order_ranks_above_recent_incidental_mentions(self):
        post, image, cache = self.order()
        for i in range(12):
            ContentPost.objects.create(title=f'中房物业退场交接移交通报{i}', status='PUBLISHED', published_at=timezone.now(),
                created_by_admin_id=self.admin.pk, doc={'type':'doc','content':[{'type':'paragraph','content':[
                    {'type':'text','text':'请求主管部门责令退出并办理交接移交，尚未收到决定。'}]}]})
        rows = self.search()
        self.assertEqual(rows[0]['id'], post.pk)
        self.assertIn('中房集团成都物业有限公司', rows[0]['text'])
        source = business_source('public_info', rows[0])
        self.assertEqual(source['images'][0]['media_id'], str(image.pk))
        self.assertEqual(merge_sources([source]), [source])
        validate_sources(self.user, [source], lock=False)

    def test_public_topic_beats_recency_and_reaches_late_quote(self):
        from apps.cyber.evidence import prepare
        for title, body in [('电梯检修公告', '本次维护范围较广。'*48 + '电梯检修需要三小时。'),
                            ('小区活动公告', '周末出行安排')]:
            ContentPost.objects.create(title=title, status='PUBLISHED', published_at=timezone.now(),
                created_by_admin_id=self.admin.pk, doc={'type':'doc','content':[{'type':'paragraph',
                'content':[{'type':'text','text':body}]}]})
        question = '小区公告说电梯检修多久？'
        rows = query_skill(self.user, 'public_info', question)
        self.assertEqual([r['title'] for r in rows], ['电梯检修公告'])
        material = prepare({**business_source('public_info', rows[0]), 'text': rows[0]['text']}, query=question)
        self.assertTrue(any('三小时' in q['text'] for q in material['evidence_quotes']))
        self.assertEqual(query_skill(self.user, 'public_info', '小区公告里游泳池水质如何？'), [])

    def test_late_ocr_and_body_are_attributable_and_revocable(self):
        from apps.cyber.evidence import prepare
        post, _, cache = self.order()
        post.doc['content'].append({'type':'paragraph','content':[{'type':'text','text':'甲'*3500+'雨棚施工工期四天。'}]})
        post.save()
        cache.text = '乙'*3800+'空调清洁费九十元。'
        cache.save()
        for query, answer in [('雨棚施工工期多久？', '四天'), ('空调清洁费是多少？', '九十元')]:
            row = query_skill(self.user, 'public_info', query)[0]
            ref = business_source('public_info', row)
            validate_sources(self.user, [ref])
            material = prepare({**row, **ref}, query=query)
            self.assertTrue(any(answer in q['text'] for q in material['evidence_quotes']))
        post.doc['content'][-1]['content'][0]['text'] = '甲'*3500+'已撤销'
        ContentPost.objects.filter(pk=post.pk).update(doc=post.doc)
        with self.assertRaisesMessage(ValueError, 'SOURCE_REVOKED'):
            validate_sources(self.user, [ref])

    def test_similar_title_does_not_suppress_body_and_colloquial_recall(self):
        for title, text in [('北区停车月卡续费公告','敬请关注后续安排。'),
                            ('服务指南','北区停车月卡续费办理地点在东门。'),
                            ('道路维修公告','施工期间绕行北门。')]:
            ContentPost.objects.create(title=title, status='PUBLISHED', published_at=timezone.now(),
                created_by_admin_id=self.admin.pk, doc={'type':'doc','content':[{'type':'paragraph',
                'content':[{'type':'text','text':text}]}]})
        for question, expected in [('公告里北区停车月卡续费办理地点在哪里？', '服务指南'),
                                   ('修马路期间走哪个门？', '道路维修公告')]:
            self.assertEqual(query_skill(self.user,'public_info',question)[0]['title'], expected)
        self.assertEqual(query_skill(self.user,'public_info','北楼游泳池保养工期多久？'), [])

    def test_regular_search_accepts_only_the_named_alias_in_current_ocr(self):
        post, _, _ = self.order()
        ContentPost.objects.create(title='其他物业退场公告', status='PUBLISHED', published_at=timezone.now(),
                                   created_by_admin_id=self.admin.pk, doc={'type':'doc','content':[]})
        rows = query_skill(self.user, 'public_info', '中房物业退场')
        self.assertEqual([r['id'] for r in rows], [post.pk])

    def test_distinctive_title_beats_newer_generic_and_weak_negative(self):
        post = ContentPost.objects.create(title='关于中秋、国庆假期业委会值班安排的通知',
            status='PUBLISHED', published_at=timezone.now(), created_by_admin_id=self.admin.pk,
            doc={'type':'doc','content':[{'type':'paragraph','content':[{'type':'text','text':'节后第一次值班'}]}]})
        ContentPost.objects.create(title='2026年设备启用公告', status='PUBLISHED', published_at=timezone.now(),
            created_by_admin_id=self.admin.pk, doc={'type':'doc','content':[]})
        with patch('apps.cyber.public_evidence._fresh_candidates', side_effect=AssertionError('full scan')):
            hits = query_skill(self.user, 'public_info', '2026年中秋国庆值班通知里，节后第一次值班是哪天？')
            self.assertEqual([row['id'] for row in hits], [post.pk])
        self.assertEqual(query_skill(self.user, 'public_info', '信息公开里有火星基地量子传送舱启用公告吗？'), [])

    def test_activity_filters_before_ranking_and_excludes_drafts(self):
        for days, status in [(150, 'PUBLISHED'), (14, 'PUBLISHED'), (1, 'DRAFT'), (6, 'PUBLISHED')]:
            ContentPost.objects.create(title=f'业主委员会工作公示{days}', status=status,
                published_at=timezone.now()-timedelta(days=days), created_by_admin_id=self.admin.pk,
                doc={'type':'doc','content':[]})
        today = timezone.localdate()
        rows = query_skill(self.user, 'public_info', '最近业委会做了哪些事',
                           start=today-timedelta(days=89),end=today)
        self.assertEqual([r['title'] for r in rows], ['业主委员会工作公示6', '业主委员会工作公示14'])

    def test_image_title_shortcut_requires_current_ocr(self):
        post, image, cache = self.order()
        post.title = '关于全小区业主代表推荐名额的通知'
        post.save()
        cache.text = '全小区业主代表推荐名额共计六十名'
        cache.save()
        with patch('apps.cyber.public_evidence._fresh_candidates', return_value=[]) as scan:
            rows = query_skill(self.user,'public_info','全小区业主代表推荐名额的通知中有多少名？')
            self.assertEqual([r['id'] for r in rows],[post.pk])
            scan.assert_not_called()
            cache.sha256 = 'c'*64
            cache.save()
            query_skill(self.user,'public_info','全小区业主代表推荐名额的通知中有多少名？')
            scan.assert_called_once()

    def test_mysql_native_match_used_when_available(self):
        post, _, _ = self.order()
        from django.db import connection
        from apps.cyber import public_evidence
        public_evidence._FULLTEXT_STATE['available'] = None
        with patch.object(connection, 'vendor', 'mysql'), patch.object(public_evidence, '_match_ids', return_value=[post.pk]) as match:
            self.assertEqual(self.search()[0]['id'], post.pk)
            self.assertTrue(match.called)
        self.assertTrue(public_evidence._FULLTEXT_STATE['available'])

    def test_mysql_fulltext_error_falls_back_to_like(self):
        post, _, _ = self.order()
        from django.db import connection, DatabaseError
        from apps.cyber import public_evidence
        public_evidence._FULLTEXT_STATE['available'] = None
        with patch.object(connection, 'vendor', 'mysql'), patch.object(public_evidence, '_match_ids', side_effect=DatabaseError('missing index')):
            self.assertEqual(self.search()[0]['id'], post.pk)
        self.assertFalse(public_evidence._FULLTEXT_STATE['available'])

    def test_missing_aggregate_index_still_finds_current_media_text(self):
        post, _, _ = self.order()
        post.search_index.delete()
        self.assertEqual(self.search()[0]['id'], post.pk)

    def test_execution_catalog_reuse_reranks_and_refreshes_ocr_and_publication(self):
        import time
        from apps.cyber.contracts import Budget, current_budget
        from apps.cyber.public_evidence import search
        post, image, cache = self.order()
        later=ContentPost.objects.create(title='中房物业交接进度',status='PUBLISHED',published_at=timezone.now(),
            created_by_admin_id=self.admin.pk,doc={'type':'doc','content':[]})
        budget = Budget(time.monotonic()+60)
        budget.execution_user = self.user
        token = current_budget.set(budget)
        try:
            first = self.search()
            self.assertTrue(budget.publication_catalogs)
            with patch('apps.cyber.public_evidence.media_map', wraps=__import__('apps.cyber.public_evidence',fromlist=['media_map']).media_map) as load:
                second = search('中房物业后续交接履行', limit=4, subject=True)
                self.assertEqual(second[0]['id'], later.pk)
                self.assertEqual(load.call_count, 1)  # Only fresh validation, no second catalog media load.
            cache.text = '中房集团成都物业有限公司已办理交接。'
            cache.save(update_fields=['text'])
            updated = self.search()
            self.assertIn('已办理交接', updated[0]['text'])
            self.assertNotEqual(business_source('public_info',first[0]), business_source('public_info',updated[0]))
            post.status = 'OFFLINE'; post.save(update_fields=['status'])
            self.assertNotIn(post.pk,[row['id'] for row in self.search()])
            with self.assertRaisesMessage(ValueError, 'SOURCE_REVOKED'):
                validate_sources(self.user, [business_source('public_info',first[0])])
        finally:
            current_budget.reset(token)

    def test_catalog_cache_does_not_bypass_account_revocation(self):
        import time
        from apps.cyber.contracts import Budget, current_budget
        self.order()
        budget=Budget(time.monotonic()+60); budget.execution_user=self.user
        token=current_budget.set(budget)
        try:
            self.search()
            from apps.accounts.models import User
            User.objects.filter(pk=self.user.pk).update(status='DISABLED')
            from apps.core.errors import ApiError
            with self.assertRaises(ApiError): self.search()
        finally: current_budget.reset(token)

    def test_stale_removed_and_wrong_company_ocr_are_not_evidence(self):
        post, image, cache = self.order()
        image.sha256 = 'b'*64
        image.save(update_fields=['sha256'])
        self.assertEqual(self.search(), [])
        image.sha256 = 'a'*64
        image.save(update_fields=['sha256'])
        post.doc = {'type':'doc','content':[]}
        post.save(update_fields=['doc'])
        self.assertEqual(self.search(), [])
        post.doc = {'type':'doc','content':[{'type':'image','attrs':{'mediaId':str(image.pk)}}]}
        post.save(update_fields=['doc'])
        cache.text = '其他物业有限公司：责令退出。'
        cache.save(update_fields=['text'])
        self.assertEqual(self.search(), [])

    def test_ocr_mutation_failure_media_removal_and_unpublish_revoke_sources(self):
        post, image, cache = self.order()
        source = business_source('public_info', self.search()[0])
        for field, changed in [('text', '内容变化'), ('state', 'FAILED'), ('sha256', 'f'*64)]:
            old = getattr(cache, field)
            setattr(cache, field, changed); cache.save(update_fields=[field])
            with self.assertRaisesMessage(ValueError, 'SOURCE_REVOKED'):
                validate_sources(self.user, [source])
            setattr(cache, field, old); cache.save(update_fields=[field])
        post.status = 'OFFLINE'; post.save(update_fields=['status'])
        with self.assertRaisesMessage(ValueError, 'SOURCE_REVOKED'):
            validate_sources(self.user, [source])

    def test_public_validation_batches_images_and_does_not_infer_dates(self):
        self.order()
        sources = [business_source('public_info', row) for row in self.search()]
        with CaptureQueriesContext(connection) as captured:
            validate_sources(self.user, sources)
        self.assertEqual(sum('content_contentpost' in q['sql'] for q in captured), 1)
        self.assertEqual(sum('content_mediaitem' in q['sql'] for q in captured), 1)

    def test_real_graph_expert_receives_order_images_and_audit_has_closed_references(self):
        post, image, _ = self.order()
        self.upload_doc('第六十九条\n拒不退出的可以请求责令限期移交退出。', kind='LAW')
        seen = []
        def stream(messages, *, budget):
            seen.append(messages)
            budget.consume('llm')
            yield expert_response(messages,'公告中的决定书识别文字显示已责令退出，当前履行及送达情况仍需核实。')
        with patch.object(providers, 'chat_stream', side_effect=stream):
            q = self.ask('中房物业拒不退场是否违法')
            self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual(q.state, 'COMPLETE')
        self.assertEqual(len(seen), 1)
        material = json.loads(seen[0][1]['content'])['dependency_results'][0]
        self.assertIn('责令限期退出物业服务区域决定书', material['text'])
        self.assertIn('中房集团成都物业有限公司', material['text'])
        self.assertIn('发布日期不等于', material['text'])
        self.assertEqual(material['sources'][0]['images'][0]['media_id'], str(image.pk))
        audit = q.traces.get(tool='execution_audit').details
        self.assertTrue(validate_snapshot(audit))
        query = next(o for o in audit['operations'] if o.get('name') == 'business_query')
        self.assertEqual(query['references'][0]['post_id'], post.pk)
        self.assertEqual(query['ocr_image_count'], 1)
        retrieval_groups = [g for g in audit['sql']['groups'] if g['location'].startswith('apps/cyber/public_evidence.py:')]
        self.assertTrue(retrieval_groups)
        self.assertTrue(all(g['purpose'] == 'business' for g in retrieval_groups))
        self.assertNotIn('中房集团成都物业有限公司', json.dumps(audit, ensure_ascii=False))

    def test_unpublished_images_never_enter_member_retrieval(self):
        post, _, _ = self.order()
        post.status='DRAFT'; post.save(update_fields=['status'])
        self.assertEqual(self.search(), [])

    def test_company_short_name_is_not_masked_as_person(self):
        from apps.cyber.privacy import protect
        with patch('apps.cyber.privacy.chat', side_effect=[
                '{"complete":true,"entities":["中房物业"]}', '{"safe":true}']):
            self.assertEqual(protect('中房物业的情况尚需核实。', {}, []), '中房物业的情况尚需核实。')
