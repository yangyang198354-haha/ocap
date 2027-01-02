"""Run from backend with python -m tests.e2e.cyber_knowledge_migration_runner."""
import os

import django
from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


def migrate(name):
    executor = MigrationExecutor(connection)
    target = [('cyber', name)]
    executor.migrate(target)
    apps = executor.loader.project_state(target).apps
    return tuple(apps.get_model('cyber', 'Cyber' + m) for m in ('Document', 'Folder', 'Chunk'))


def main():
    os.environ['DJANGO_SETTINGS_MODULE'] = 'config.test_settings'
    django.setup()
    if connection.vendor != 'sqlite' or connection.settings_dict['NAME'] != ':memory:':
        raise RuntimeError('This migration check requires an isolated SQLite memory database')
    settings.MIGRATION_MODULES = {}
    before, after = '0010_cyber_feature_setting', '0011_knowledge_workspace'
    Document, Folder, Chunk = migrate(before)
    parent = Folder.objects.create(name='Shared')
    folder = Folder.objects.create(name='Rules', parent=parent)
    expected = {}
    for kind in ('GENERAL', 'LAW', 'CASE'):
        row = Document.objects.create(
            title=kind, kind=kind, folder=folder, state='READY', active=True,
            revision=7, version=4, private_path=kind + '.docx',
        )
        chunk = Chunk.objects.create(
            document=row, revision=7, chunk_no=0, text=kind, locator='p1',
            embedding=b'1234', dimension=1, model_fingerprint='model',
        )
        expected[row.pk] = (kind, chunk.pk)

    for name in (after, before, after):
        Document, Folder, Chunk = migrate(name)
        assert Document.objects.count() == Chunk.objects.count() == len(expected)
        assert Folder.objects.get(pk=folder.pk).parent_id == parent.pk
        for doc_id, (kind, chunk_id) in expected.items():
            row = Document.objects.get(pk=doc_id)
            assert row.kind == row.title == kind and row.folder_id == folder.pk
            assert row.active and row.state == 'READY' and row.revision == 7 and row.version == 4
            assert row.private_path == kind + '.docx'
            chunk = Chunk.objects.get(pk=chunk_id, document_id=doc_id)
            assert chunk.embedding == b'1234' and chunk.revision == 7 and chunk.text == kind
            assert chunk.model_fingerprint == 'model'
            if name == after:
                assert not (row.paused or row.trashed_at or row.trash_state or row.folder.scope)
                assert row.edition == row.note == ''
        print(name, 'OK')

    Document.objects.filter(kind='CASE').update(paused=True, active=False, edition='V3', note='note')
    previous = list(Document.objects.order_by('pk').values())
    chunks = list(Chunk.objects.order_by('pk').values())
    folders = list(Folder.objects.order_by('pk').values())
    Document, Folder, Chunk = migrate('0012_knowledge_governance')
    assert list(Document.objects.order_by('pk').values(*previous[0])) == previous
    assert list(Chunk.objects.order_by('pk').values()) == chunks
    assert list(Folder.objects.order_by('pk').values()) == folders
    for row in Document.objects.all():
        assert not row.slicing and row.valid_from is None and row.valid_until is None
    print('0012_knowledge_governance OK')
    snapshot = list(Document.objects.order_by('pk').values())
    for name in ('0013_knowledge_lab', '0012_knowledge_governance', '0013_knowledge_lab'):
        Document, Folder, Chunk = migrate(name)
        assert list(Document.objects.order_by('pk').values()) == snapshot
        assert list(Chunk.objects.order_by('pk').values()) == chunks
        assert list(Folder.objects.order_by('pk').values()) == folders
        print(name, 'OK')


if __name__ == '__main__':
    main()
