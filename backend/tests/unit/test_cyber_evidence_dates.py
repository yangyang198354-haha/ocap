import copy
from types import SimpleNamespace
from django.test import SimpleTestCase
from apps.cyber.evidence_dates import extract,sha,render,conflicts,audit_facts,valid_audit_facts,model_facts,ORDER
from apps.cyber.public_evidence import version

MEDIA='4d9c8646-9145-4322-82cc-5a0e8de07393'
OTHER='80a815c3-8b56-42b2-9461-83e89e5e6161'
ISSUER='成都市成华区住房建设和交通运输局'


class DateEvidenceTests(SimpleTestCase):
    def evidence(self,signature='2026年1月31日',extra='',padding='',other=None):
        def image(day):
            return f'{ISSUER}\n{ORDER}\n中房集团成都物业有限公司：\n我局于2026年1月18日收到移交。\n截至2026年1月30日仍未退出，责令2026年2月2日00:00前退出。\n如对本决定不服，自收到决定起60日内申请复议。\n{extra}\n{padding}\n{ISSUER}\n{day}'
        texts={MEDIA:image(signature)}
        if other is not None:texts[OTHER]=image(other)
        row={'id':73,'title':'关于《'+ORDER+'》的情况更新','source_date':'2026-02-02 13:19:00+00:00',
             'text':'\n图片文字\n'+texts[MEDIA][:3000],
             'images':[{'media_id':key,'text_hash':sha(value),'sha256':'a'*64,'text':value[:3000]} for key,value in texts.items()]}
        media={key:SimpleNamespace(text=SimpleNamespace(text=value)) for key,value in texts.items()}
        fact=extract(row,media)
        fact['source_id']='biz:public_info:73:'+version(row)
        return row,fact

    def test_signature_is_not_publication_deadline_or_appeal_period(self):
        _,fact=self.evidence()
        self.assertEqual(fact['publication']['date'],'2026-02-02')
        self.assertEqual(fact['signature']['date'],'2026-01-31')
        self.assertEqual(fact['delivery']['status'],'not_observed')
        self.assertEqual(fact['signature']['candidates'][0]['media_id'],MEDIA)

    def test_signature_beyond_three_thousand_characters_survives(self):
        row,fact=self.evidence(padding='仅为OCR测试样本。'*500)
        self.assertNotIn('2026年1月31日',row['text'])
        self.assertNotIn('2026年1月31日',row['images'][0]['text'])
        self.assertEqual(fact['signature']['date'],'2026-01-31')
        self.assertGreater(fact['signature']['candidates'][0]['offset'],3000)
        self.assertEqual(version(row),version({**row,'date_evidence':fact}))

    def test_chinese_digits_and_duplicate_images_preserve_date(self):
        _,fact=self.evidence(signature='二〇二六年一月三十一日',other='2026年1月31日')
        self.assertEqual(fact['signature']['status'],'observed')
        self.assertEqual(fact['signature']['date'],'2026-01-31')
        self.assertEqual(len(fact['signature']['candidates']),2)

    def test_conflicting_ocr_dates_are_not_silently_selected(self):
        _,fact=self.evidence(other='2026年1月30日')
        self.assertEqual(fact['signature']['status'],'conflict')
        self.assertIsNone(fact['signature']['date'])
        self.assertIn('冲突',render([fact]))
        self.assertTrue(conflicts('决定落款日期2026年1月31日。',[fact]))

    def test_body_dates_are_not_used_as_a_missing_signature(self):
        _,fact=self.evidence(signature='公众号·枫和苑Publish')
        self.assertEqual(fact['signature']['status'],'not_observed')
        self.assertIsNone(fact['signature']['date'])

    def test_explicit_delivery_date_is_separate(self):
        _,fact=self.evidence(extra='送达日期：2026年2月1日')
        self.assertEqual(fact['delivery']['date'],'2026-02-01')
        self.assertEqual(fact['signature']['date'],'2026-01-31')

    def test_explicit_inline_signature_label_is_not_lost(self):
        _,fact=self.evidence(signature='结束',extra='决定书落款日期：2026年1月31日。')
        self.assertEqual(fact['signature']['date'],'2026-01-31')

    def test_planned_or_conditional_service_is_not_observed(self):
        for extra in ('拟于2026年2月1日送达','若决定于2026年2月1日送达','送达日期：2026年2月1日（待核实）'):
            with self.subTest(extra=extra):
                _,fact=self.evidence(extra=extra)
                self.assertEqual(fact['delivery']['status'],'not_observed')

    def test_publication_date_uses_beijing_calendar(self):
        row,_=self.evidence()
        row['source_date']='2026-02-02 20:30:00+00:00'
        text=f'{ISSUER}\n{ORDER}\n{ISSUER}\n2026年1月31日'
        row['images'][0]['text_hash']=sha(text)
        fact=extract(row,{MEDIA:SimpleNamespace(text=SimpleNamespace(text=text))})
        self.assertEqual(fact['publication']['date'],'2026-02-03')

    def test_guard_detects_denial_wrong_roles_and_inferred_service(self):
        _,fact=self.evidence()
        for text in ('材料未提供决定书落款、送达及后续执行。','决定书落款日期不明。',
                     '决定落款日期为2026-02-02。','公告发布日期2026年1月31日。','送达日期为2026年2月2日。'):
            with self.subTest(text=text):self.assertTrue(conflicts(text,[fact]))
        for text in ('落款2026年1月31日，送达仍不详。','尚未提供决定书送达回证。',
                     '材料仍缺少送达回证，不能仅凭落款推断当前履行。',
                     '公告发布日期2026-02-02，决定落款日期2026-01-31；未见送达日期。'):
            with self.subTest(text=text):self.assertFalse(conflicts(text,[fact]))

    def test_republished_order_keeps_guard_with_distinct_publication_dates(self):
        _,fact=self.evidence()
        repost=copy.deepcopy(fact)
        repost['post_id']=21
        repost['publication']['date']='2026-11-20'
        facts=[fact,repost]
        self.assertFalse(conflicts(render(facts),facts))
        for text in ('决定落款日期2026-02-02。','未提供决定书落款。',
                     '公告发布日期2026-01-31。','送达日期为2026-02-02。'):
            with self.subTest(text=text):self.assertTrue(conflicts(text,facts))

    def test_audit_has_closed_source_bound_facts_without_raw_ocr(self):
        _,fact=self.evidence(other='2026年1月31日')
        rows=audit_facts([fact]);self.assertTrue(valid_audit_facts(rows))
        self.assertNotIn(ISSUER,str(rows))
        view=model_facts([fact])[0]
        self.assertEqual(view['signature']['date'],'2026-01-31')
        self.assertEqual(view['signature']['candidates'][0]['quote'],fact['signature']['candidates'][0]['quote'])
        self.assertNotIn('text_hash',view['signature']['candidates'][0])
        tampered=copy.deepcopy(rows);tampered[0]['post_id']=99
        self.assertFalse(valid_audit_facts(tampered))
        tampered=copy.deepcopy(rows);tampered[0]['quote']='untrusted'
        self.assertFalse(valid_audit_facts(tampered))
