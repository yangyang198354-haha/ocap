from apps.content.models import ContentPost
from apps.polls.models import Poll
from django.utils import timezone
from tests.integration.test_content_api import ContentTestBase, PNG, para


class MiniSyncTests(ContentTestBase):
    def test_closed_poll_requires_same_viewer_and_live_access(self):
        poll = Poll.objects.create(creator=self.member, deadline=timezone.now(), title='已结束', status='CLOSED')
        path = f'/polls/{poll.pk}'
        data = self.get(path)
        known = data['revision']
        self.assertTrue(self.get(path, known=known)['unchanged'])
        _, other = self.make_user()
        self.assertIn('results', self.api('get', path, {'sync': 1, 'known': known}, token=other).data)
        self.assertNotIn('revision', self.api('get', path, token=self.member_token).data)

    def get(self, url, **params):
        return self.assert_ok(self.api('get', url, {'sync': 1, **params}, token=self.member_token)).json()

    def publish_article(self, title, blocks=None):
        pk = self.create_post(title, blocks).data['id']
        self.assert_ok(self.publish(pk))
        return pk

    def test_versions_revalidate_identity_and_do_not_leak_tasks(self):
        first = self.get('/me')
        self.assertNotIn('approvals', first['sync'])
        known = first['sync']['profile']
        self.assertEqual(self.get('/me', known=known), {'sync': first['sync']})
        self.publish_article('通知')
        updated = self.get('/me', known=known)
        self.assertNotEqual(updated['sync']['info'], first['sync']['info'])
        self.assertEqual(updated['sync']['polls'], first['sync']['polls'])
        self.make_seat(self.member)
        changed = self.get('/me', known=known)
        self.assertIn('approvals', changed['sync'])
        self.assertIn('identities', changed)
        self.assertNotEqual(changed['sync']['permissions'], first['sync']['permissions'])
        self.assertNotIn('sync', self.api('get', '/me', token=self.member_token).data)
        self.assertEqual(self.api('get', '/me', {'sync': 1}).status_code, 401)

    def test_delta_reorders_and_drops_offline_rows(self):
        first = self.publish_article('一')
        second = self.publish_article('二')
        data = self.get('/info/posts', discovery=1)
        known = ','.join(data['order'])
        self.assertEqual(self.get('/info/posts', discovery=1, known=known)['results'], [])
        third = self.publish_article('三')
        ContentPost.objects.filter(pk=second).update(status='OFFLINE')
        delta = self.get('/info/posts', discovery=1, known=known)
        self.assertEqual([row['id'] for row in delta['results']], [third])
        self.assertEqual(delta['order'], [delta['results'][0]['revision'], data['order'][1]])
        self.assertEqual(data['results'][1]['id'], first)
        self.assertEqual(len(self.get('/info/posts', discovery=1, known='invalid')['results']), 2)

    def test_detail_validates_publication_and_versions_images(self):
        media = self.upload_media(PNG).data['id']
        pk = self.publish_article('图文', [para('正文'), {'type': 'image', 'attrs': {'mediaId': media}}])
        path = f'/info/posts/{pk}'
        data = self.get(path, fmt='blocks')
        self.assertTrue(data['pages'][0]['blocks'][1]['image_version'])
        known = data['revision']
        self.assertEqual(self.get(path, fmt='blocks', known=known), {'revision': known, 'unchanged': True})
        ContentPost.objects.filter(pk=pk).update(title='标题变更')
        self.assertNotEqual(self.get(path, fmt='blocks', known=known)['revision'], known)
        ContentPost.objects.filter(pk=pk).update(status='OFFLINE')
        self.assertEqual(self.api('get', path, {'fmt': 'blocks', 'sync': 1, 'known': known},
                                  token=self.member_token).status_code, 404)
