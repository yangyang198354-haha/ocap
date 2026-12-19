"""TC-INT-KB: knowledge-base folder tree, organization, permissions, audit and contract."""
import io
import os
import re
import struct
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import tag
from django.urls import resolve
from django.utils import timezone

from apps.core.models import AuditLog
from apps.cyber import rag
from apps.cyber.models import CyberChunk, CyberDocument, CyberFolder, CyberJob
from tests.support import ApiTestBase


def docx_file(name: str = "fact.docx", text: str = "公开事实529") -> SimpleUploadedFile:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("word/document.xml", f'<w:document xmlns:w="urn:word"><w:t>{text}</w:t></w:document>')
    return SimpleUploadedFile(name, data.getvalue())


@tag("integration")
class CyberKbFilesIntegrationTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        rag.clear_corpus_cache()
        self.admin, self.admin_token = self.make_admin()
        self.user, self.user_token = self.make_user()
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = patch.dict(os.environ, {"CYBER_PRIVATE_ROOT": self.directory.name})
        root.start()
        self.addCleanup(root.stop)

    def tearDown(self):
        rag.clear_corpus_cache()
        super().tearDown()

    # ---------- helpers ----------
    def mk_folder(self, name, parent_id=None):
        payload = {"name": name}
        if parent_id is not None:
            payload["parent_id"] = parent_id
        return self.api("post", "/admin/cyber/folders", payload, token=self.admin_token)

    def put_doc(self, title="公开历史资料", kind="GENERAL", folder_id=None, file_name="fact.docx", text="公开事实529"):
        data = {"title": title, "kind": kind}
        if folder_id is not None:
            data["folder_id"] = str(folder_id)
        return self.upload("/admin/cyber/documents", {"file": docx_file(file_name, text)}, data, token=self.admin_token)

    def patch_doc(self, doc_id, data):
        return self.client_for(self.admin_token).patch(f"/api/v1/admin/cyber/documents/{doc_id}", data, format="multipart")

    # ---------- folders ----------
    def test_tc_int_kb_001_folder_create_hierarchy_tree_and_duplicate_rules(self):
        """US-426,427 / AC-500-01,500-02,500-03,501-01: create root/child/grandchild, tree and duplicate rules."""
        root = self.mk_folder("  法律法规  ")
        self.assertEqual(root.status_code, 201, root.content)
        self.assertEqual(root.data["name"], "法律法规")
        self.assertIsNone(root.data["parent_id"])
        self.assertEqual(root.data["version"], 1)
        child = self.mk_folder("2026", root.data["id"])
        self.assertEqual(child.status_code, 201)
        self.assertEqual(child.data["parent_id"], root.data["id"])
        grand = self.mk_folder("子项", child.data["id"])
        self.assertEqual(grand.status_code, 201)

        blank = self.mk_folder("   ")
        self.assert_error(blank, 400, "FOLDER_INVALID")
        too_long = self.mk_folder("a" * 201)
        self.assert_error(too_long, 400, "FOLDER_INVALID")
        missing_parent = self.mk_folder("孤立", 999999)
        self.assert_error(missing_parent, 404, "FOLDER_NOT_FOUND")
        duplicate_root = self.mk_folder("法律法规")
        self.assert_error(duplicate_root, 409, "FOLDER_NAME_CONFLICT")
        duplicate_child = self.mk_folder("2026", root.data["id"])
        self.assert_error(duplicate_child, 409, "FOLDER_NAME_CONFLICT")
        same_name_elsewhere = self.mk_folder("2026", grand.data["id"])
        self.assertEqual(same_name_elsewhere.status_code, 201)

        tree = self.api("get", "/admin/cyber/folders", token=self.admin_token)
        self.assertEqual(tree.status_code, 200)
        self.assertEqual([node["name"] for node in tree.data["folders"]], ["法律法规"])
        self.assertEqual(len(tree.data["folders"][0]["children"]), 1)
        self.assertEqual(tree.data["folders"][0]["children"][0]["name"], "2026")
        self.assertEqual(tree.data["folders"][0]["children"][0]["document_count"], 0)
        self.assertEqual(tree.data["root_document_count"], 0)

    def test_tc_int_kb_002_folder_rename_move_cycle_and_version_conflict(self):
        """US-429,430,437 / AC-503-01,503-02,504-01,504-02,504-03,511-02,511-03."""
        a = self.mk_folder("A").data
        a1 = self.mk_folder("A1", a["id"]).data
        b = self.mk_folder("B").data
        doc = self.put_doc("A内资料", folder_id=a["id"]).data

        renamed = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                           {"name": "A2", "expected_version": 1}, token=self.admin_token)
        self.assertEqual(renamed.status_code, 200)
        self.assertEqual(renamed.data["name"], "A2")
        self.assertEqual(renamed.data["version"], 2)
        self.assertEqual(CyberDocument.objects.get(pk=doc["id"]).folder_id, a["id"])
        self.assertEqual(CyberFolder.objects.get(pk=a1["id"]).parent_id, a["id"])
        blank = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                         {"name": "  ", "expected_version": 2}, token=self.admin_token)
        self.assert_error(blank, 400, "FOLDER_INVALID")
        self.assertEqual(CyberFolder.objects.get(pk=a["id"]).name, "A2")

        moved = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                         {"parent_id": b["id"], "expected_version": 2}, token=self.admin_token)
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.data["parent_id"], b["id"])
        self.assertEqual(moved.data["version"], 3)
        self.assertEqual(CyberFolder.objects.get(pk=a1["id"]).parent_id, a["id"])
        self.assertEqual(CyberDocument.objects.get(pk=doc["id"]).folder_id, a["id"])

        into_child = self.api("patch", f"/admin/cyber/folders/{b['id']}",
                              {"parent_id": a1["id"], "expected_version": 1}, token=self.admin_token)
        self.assert_error(into_child, 400, "FOLDER_CYCLE")
        into_self = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                             {"parent_id": a["id"], "expected_version": 3}, token=self.admin_token)
        self.assert_error(into_self, 400, "FOLDER_CYCLE")
        stale = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                         {"name": "过期", "expected_version": 1}, token=self.admin_token)
        self.assert_error(stale, 409, "REVISION_CONFLICT")
        self.assertEqual(CyberFolder.objects.get(pk=a["id"]).name, "A2")

        to_root = self.api("patch", f"/admin/cyber/folders/{a1['id']}",
                           {"parent_id": None, "expected_version": 1}, token=self.admin_token)
        self.assertEqual(to_root.status_code, 200)
        self.assertIsNone(to_root.data["parent_id"])

        # conflict when moving to a parent that already has the same-name child
        c = self.mk_folder("C", b["id"]).data
        clash = self.api("patch", f"/admin/cyber/folders/{c['id']}",
                         {"name": "A2", "parent_id": b["id"], "expected_version": 1}, token=self.admin_token)
        self.assert_error(clash, 409, "FOLDER_NAME_CONFLICT")
        both = self.api("patch", f"/admin/cyber/folders/{c['id']}",
                        {"name": "C2", "parent_id": None, "expected_version": 1}, token=self.admin_token)
        self.assertEqual(both.status_code, 200)
        self.assertEqual(both.data["name"], "C2")
        self.assertIsNone(both.data["parent_id"])

    def test_tc_int_kb_003_folder_delete_empty_only_and_conflicts(self):
        """US-431,437 / AC-505-01,505-02,511-02: empty delete, child/doc block, version required/conflict."""
        empty = self.mk_folder("临时").data
        no_version = self.api("delete", f"/admin/cyber/folders/{empty['id']}", token=self.admin_token)
        self.assert_error(no_version, 400, "VERSION_REQUIRED")
        stale = self.api("delete", f"/admin/cyber/folders/{empty['id']}?expected_version=9", token=self.admin_token)
        self.assert_error(stale, 409, "REVISION_CONFLICT")
        gone = self.api("delete", f"/admin/cyber/folders/{empty['id']}?expected_version=1", token=self.admin_token)
        self.assertEqual(gone.status_code, 200)
        self.assertEqual(gone.data, {"id": empty["id"], "state": "DELETED"})
        self.assertFalse(CyberFolder.objects.filter(pk=empty["id"]).exists())
        self.assert_error(
            self.api("delete", f"/admin/cyber/folders/{empty['id']}?expected_version=1", token=self.admin_token),
            404, "FOLDER_NOT_FOUND")

        parent = self.mk_folder("法律法规").data
        child = self.mk_folder("子文件夹", parent["id"]).data
        blocked_child = self.api("delete", f"/admin/cyber/folders/{parent['id']}?expected_version=1",
                                 token=self.admin_token)
        self.assert_error(blocked_child, 409, "FOLDER_NOT_EMPTY")
        doc = self.put_doc("法规资料", folder_id=parent["id"]).data
        self.assertEqual(CyberFolder.objects.filter(pk=parent["id"]).exists(), True)
        self.api("delete", f"/admin/cyber/folders/{child['id']}?expected_version=1", token=self.admin_token)
        blocked_doc = self.api("delete", f"/admin/cyber/folders/{parent['id']}?expected_version=1",
                               token=self.admin_token)
        self.assert_error(blocked_doc, 409, "FOLDER_NOT_EMPTY")
        self.api("delete", f"/admin/cyber/documents/{doc['id']}?expected_version=1", token=self.admin_token)
        delete_parent = self.api("delete", f"/admin/cyber/folders/{parent['id']}?expected_version=1",
                                 token=self.admin_token)
        self.assertEqual(delete_parent.status_code, 200)

    # ---------- upload/edit/rename/move/delete ----------
    def test_tc_int_kb_004_upload_with_folder_root_and_invalid_target(self):
        """US-428,438 / AC-502-01,502-02,502-03,512-02."""
        folder = self.mk_folder("法律法规").data
        created = self.put_doc("法规条文", kind="LAW", folder_id=folder["id"])
        self.assertEqual(created.status_code, 202, created.content)
        self.assertEqual(created.data["folder_id"], folder["id"])
        self.assertEqual(created.data["folder_name"], "法律法规")
        self.assertEqual(created.data["kind"], "LAW")
        self.assertEqual(created.data["version"], 1)
        self.assertEqual(str(created.data["source_date"]), timezone.localdate().isoformat())

        root_doc = self.put_doc("根目录资料")
        self.assertEqual(root_doc.status_code, 202)
        self.assertIsNone(root_doc.data["folder_id"])
        self.assertIsNone(root_doc.data["folder_name"])

        before_docs = CyberDocument.objects.count()
        before_files = sorted(Path(self.directory.name).rglob("*"))
        bad = self.put_doc("坏目标", folder_id=999999)
        self.assert_error(bad, 404, "FOLDER_NOT_FOUND")
        malformed_target = self.upload(
            "/admin/cyber/documents",
            {"file": docx_file("x.docx")},
            {"title": "坏格式", "kind": "GENERAL", "folder_id": "abc"},
            token=self.admin_token)
        self.assert_error(malformed_target, 400, "FOLDER_INVALID")
        self.assertEqual(CyberDocument.objects.count(), before_docs)
        after_files = sorted(Path(self.directory.name).rglob("*"))
        self.assertEqual(len(after_files), len(before_files))

        case_bad = self.upload("/admin/cyber/documents",
                               {"file": SimpleUploadedFile("案件.png", b"\x89PNG\r\n\x1a\n")},
                               {"title": "案件", "kind": "CASE", "folder_id": str(folder["id"])},
                               token=self.admin_token)
        self.assert_error(case_bad, 400, "FILE_INVALID")

        case_word = self.upload(
            "/admin/cyber/documents",
            {"file": docx_file("案件.docx")},
            {"title": "案件Word", "kind": "CASE", "folder_id": str(folder["id"])},
            token=self.admin_token)
        self.assertEqual(case_word.status_code, 202, case_word.content)
        self.assertEqual(case_word.data["kind"], "CASE")
        self.assertEqual(case_word.data["state"], "QUEUED")

    def test_tc_int_kb_005_document_edit_keeps_or_changes_folder_and_preserves_cas(self):
        """US-433 / AC-507-01,507-02,507-03."""
        a = self.mk_folder("A").data
        b = self.mk_folder("B").data
        doc = self.put_doc("原始资料", folder_id=a["id"]).data
        jobs_before = CyberJob.objects.count()

        meta = self.patch_doc(doc["id"], {"expected_revision": 1, "title": "修改标题", "kind": "GENERAL"})
        self.assertEqual(meta.status_code, 202, meta.content)
        self.assertEqual(meta.data["folder_id"], a["id"])
        self.assertEqual(meta.data["revision"], 2)
        self.assertEqual(meta.data["version"], 2)
        self.assertEqual(meta.data["state"], "QUEUED")
        self.assertEqual(CyberJob.objects.count(), jobs_before + 1)

        replaced = self.patch_doc(doc["id"], {"expected_revision": 2, "title": "替换后", "kind": "GENERAL",
                                              "folder_id": "", "file": docx_file("new.docx", "新事实")})
        self.assertEqual(replaced.status_code, 202, replaced.content)
        self.assertIsNone(replaced.data["folder_id"])
        self.assertEqual(replaced.data["revision"], 3)
        self.assertEqual(replaced.data["version"], 3)
        self.assertEqual(str(replaced.data["source_date"]), timezone.localdate().isoformat())

        moved_edit = self.patch_doc(doc["id"], {"expected_revision": 3, "title": "编辑到B", "kind": "GENERAL",
                                                "folder_id": str(b["id"])})
        self.assertEqual(moved_edit.status_code, 202, moved_edit.content)
        self.assertEqual(moved_edit.data["folder_id"], b["id"])
        self.assertEqual(moved_edit.data["folder_name"], "B")

        stale = self.patch_doc(doc["id"], {"expected_revision": 1, "title": "过期", "kind": "GENERAL"})
        self.assert_error(stale, 409, "REVISION_CONFLICT")
        row = CyberDocument.objects.get(pk=doc["id"])
        self.assertEqual((row.title, row.folder_id, row.revision, row.version), ("编辑到B", b["id"], 4, 4))

        case_bad = self.upload("/admin/cyber/documents",
                               {"file": SimpleUploadedFile("bad.png", b"\x89PNG\r\n\x1a\n")},
                               {"title": "案件", "kind": "CASE", "folder_id": str(b["id"])},
                               token=self.admin_token)
        self.assert_error(case_bad, 400, "FILE_INVALID")
        bad_folder = self.patch_doc(doc["id"], {"expected_revision": 4, "title": "坏目标", "kind": "GENERAL",
                                                "folder_id": "999999"})
        self.assert_error(bad_folder, 404, "FOLDER_NOT_FOUND")
        row.refresh_from_db()
        self.assertEqual((row.title, row.folder_id), ("编辑到B", b["id"]))

    def test_tc_int_kb_006_document_rename_title_only_and_rag_title(self):
        """US-432,437,438 / AC-506-01,506-02,506-03,511-02,512-02."""
        folder = self.mk_folder("法律法规").data
        document = CyberDocument.objects.create(
            title="旧标题", kind="GENERAL", active=True, state="READY", revision=1, folder_id=folder["id"])
        CyberChunk.objects.create(document=document, revision=1, chunk_no=0, text="物业退场事实",
                                  locator="page:0", embedding=struct.pack("<ff", 1.0, 0.0),
                                  dimension=2, model_fingerprint="test")
        jobs_before = CyberJob.objects.count()
        with patch("apps.cyber.rag.rag_cache_enabled", return_value=True), \
                patch("apps.cyber.providers.fingerprint", return_value="test"), \
                patch("apps.cyber.providers.embed", side_effect=lambda texts: [[1.0, 0.0] for _ in texts]):
            first = rag.search("物业退场", kind="GENERAL", limit=5)
            self.assertEqual([hit.title for hit in first], ["旧标题"])
            renamed = self.api("post", f"/admin/cyber/documents/{document.pk}/rename",
                               {"title": "  新标题  ", "expected_version": 1}, token=self.admin_token)
            self.assertEqual(renamed.status_code, 200, renamed.content)
            self.assertEqual(renamed.data["title"], "新标题")
            self.assertEqual(renamed.data["revision"], 1)
            self.assertEqual(renamed.data["version"], 2)
            self.assertEqual(renamed.data["state"], "READY")
            self.assertEqual(renamed.data["folder_id"], folder["id"])
            self.assertEqual(CyberJob.objects.count(), jobs_before)
            second = rag.search("物业退场", kind="GENERAL", limit=5)
            self.assertEqual([hit.title for hit in second], ["新标题"])
            self.assertEqual([hit.revision for hit in second], [1])

        blank = self.api("post", f"/admin/cyber/documents/{document.pk}/rename",
                         {"title": "   ", "expected_version": 2}, token=self.admin_token)
        self.assert_error(blank, 400, "DOCUMENT_INVALID")
        stale = self.api("post", f"/admin/cyber/documents/{document.pk}/rename",
                         {"title": "过期标题", "expected_version": 1}, token=self.admin_token)
        self.assert_error(stale, 409, "REVISION_CONFLICT")
        self.assertEqual(CyberDocument.objects.get(pk=document.pk).title, "新标题")
        no_version = self.api("post", f"/admin/cyber/documents/{document.pk}/rename",
                              {"title": "缺版本"}, token=self.admin_token)
        self.assert_error(no_version, 400, "VERSION_REQUIRED")
        missing = self.api("post", "/admin/cyber/documents/999999/rename",
                           {"title": "不存在", "expected_version": 1}, token=self.admin_token)
        self.assert_error(missing, 404, "NOT_FOUND")

    def test_tc_int_kb_007_document_move_and_validation(self):
        """US-435,437 / AC-509-01,509-02,509-03,511-02."""
        a = self.mk_folder("A").data
        b = self.mk_folder("B").data
        doc = self.put_doc("A资料", folder_id=a["id"]).data
        jobs_before = CyberJob.objects.count()
        moved = self.api("post", f"/admin/cyber/documents/{doc['id']}/move",
                         {"folder_id": b["id"], "expected_version": 1}, token=self.admin_token)
        self.assertEqual(moved.status_code, 200, moved.content)
        self.assertEqual(moved.data["folder_id"], b["id"])
        self.assertEqual(moved.data["folder_name"], "B")
        self.assertEqual(moved.data["version"], 2)
        self.assertEqual(moved.data["revision"], 1)
        self.assertEqual((moved.data["title"], moved.data["kind"], moved.data["state"]), ("A资料", "GENERAL", "QUEUED"))
        self.assertEqual(CyberJob.objects.count(), jobs_before)

        to_root = self.api("post", f"/admin/cyber/documents/{doc['id']}/move",
                           {"folder_id": None, "expected_version": 2}, token=self.admin_token)
        self.assertEqual(to_root.status_code, 200)
        self.assertIsNone(to_root.data["folder_id"])
        self.assertEqual(to_root.data["version"], 3)

        missing_key = self.api("post", f"/admin/cyber/documents/{doc['id']}/move",
                               {"expected_version": 3}, token=self.admin_token)
        self.assert_error(missing_key, 400, "FOLDER_INVALID")
        bad_target = self.api("post", f"/admin/cyber/documents/{doc['id']}/move",
                              {"folder_id": 999999, "expected_version": 3}, token=self.admin_token)
        self.assert_error(bad_target, 404, "FOLDER_NOT_FOUND")
        stale = self.api("post", f"/admin/cyber/documents/{doc['id']}/move",
                         {"folder_id": b["id"], "expected_version": 2}, token=self.admin_token)
        self.assert_error(stale, 409, "REVISION_CONFLICT")
        row = CyberDocument.objects.get(pk=doc["id"])
        self.assertIsNone(row.folder_id)
        self.assertEqual(row.version, 3)

    def test_tc_int_kb_008_document_delete_version_folder_and_list_hide(self):
        """US-434,437,438 / AC-508-01,508-02,511-02,512-01."""
        folder = self.mk_folder("法律法规").data
        doc = self.put_doc("待删资料", folder_id=folder["id"]).data
        CyberChunk.objects.create(document_id=doc["id"], revision=1, chunk_no=0, text="事实",
                                  locator="page:0", embedding=struct.pack("<ff", 1.0, 0.0),
                                  dimension=2, model_fingerprint="test")
        stale = self.api("delete", f"/admin/cyber/documents/{doc['id']}?expected_version=9", token=self.admin_token)
        self.assert_error(stale, 409, "REVISION_CONFLICT")
        gone = self.api("delete", f"/admin/cyber/documents/{doc['id']}?expected_version=1", token=self.admin_token)
        self.assertEqual(gone.status_code, 200, gone.content)
        self.assertEqual(gone.data, {"state": "DELETED"})
        row = CyberDocument.objects.get(pk=doc["id"])
        self.assertEqual((row.state, row.folder_id, row.version), ("DELETED", None, 2))
        self.assertFalse(CyberChunk.objects.filter(document_id=doc["id"]).exists())
        self.assertEqual(self.api("get", f"/admin/cyber/documents?folder_id={folder['id']}",
                                  token=self.admin_token).data["count"], 0)
        self.assertEqual(self.api("get", "/admin/cyber/documents?folder_id=root",
                                  token=self.admin_token).data["count"], 0)
        self.assertEqual(self.api("get", "/admin/cyber/documents", token=self.admin_token).data["count"], 0)
        tree = self.api("get", "/admin/cyber/folders", token=self.admin_token)
        self.assertEqual(tree.data["root_document_count"], 0)
        self.assertEqual(tree.data["folders"][0]["document_count"], 0)
        again = self.api("delete", f"/admin/cyber/documents/{doc['id']}?expected_version=2", token=self.admin_token)
        self.assert_error(again, 409, "REVISION_CONFLICT")
        # folder is empty now and can be deleted; legacy delete without expected_version still works
        doc2 = self.put_doc("旧接口删除", folder_id=folder["id"]).data
        legacy = self.api("delete", f"/admin/cyber/documents/{doc2['id']}", token=self.admin_token)
        self.assertEqual(legacy.status_code, 200)
        self.assertEqual(self.api("delete", f"/admin/cyber/folders/{folder['id']}?expected_version=1",
                                  token=self.admin_token).status_code, 200)

    # ---------- lists/search/legacy ----------
    def test_tc_int_kb_009_list_filters_keyword_and_existing_docs_root(self):
        """US-427,436,438 / AC-501-01,501-03,510-01,510-02,512-01."""
        folder = self.mk_folder("法律法规").data
        other = self.mk_folder("其他").data
        root_doc = self.put_doc("根目录条例").data
        folder_doc = self.put_doc("条例甲", folder_id=folder["id"]).data
        other_doc = self.put_doc("条例乙", folder_id=other["id"]).data
        legacy = CyberDocument.objects.create(title="遗留旧资料", kind="CASE", state="READY", active=True)
        self.assertIsNone(legacy.folder_id)
        self.assertEqual(legacy.version, 1)

        root_list = self.api("get", "/admin/cyber/documents?folder_id=root", token=self.admin_token)
        self.assertEqual({row["id"] for row in root_list.data["results"]}, {root_doc["id"], legacy.pk})
        folder_list = self.api("get", f"/admin/cyber/documents?folder_id={folder['id']}", token=self.admin_token)
        self.assertEqual([row["id"] for row in folder_list.data["results"]], [folder_doc["id"]])
        combined = self.api("get", f"/admin/cyber/documents?folder_id={folder['id']}&q=条例",
                            token=self.admin_token)
        self.assertEqual([row["id"] for row in combined.data["results"]], [folder_doc["id"]])
        self.assertEqual(self.api("get", f"/admin/cyber/documents?folder_id={other['id']}&q=条例",
                                  token=self.admin_token).data["count"], 1)
        self.assertEqual(self.api("get", "/admin/cyber/documents?q=不存在关键字",
                                  token=self.admin_token).data["count"], 0)
        all_docs = self.api("get", "/admin/cyber/documents", token=self.admin_token)
        self.assertEqual(all_docs.data["count"], 4)
        row = next(item for item in all_docs.data["results"] if item["id"] == legacy.pk)
        self.assertEqual((row["folder_id"], row["folder_name"], row["version"]), (None, None, 1))
        self.assertEqual((row["title"], row["kind"], row["state"]), ("遗留旧资料", "CASE", "READY"))
        folder_row = next(item for item in folder_list.data["results"] if item["id"] == folder_doc["id"])
        self.assertEqual((folder_row["folder_id"], folder_row["folder_name"], folder_row["version"]),
                         (folder["id"], "法律法规", 1))

        self.assert_error(self.api("get", "/admin/cyber/documents?folder_id=nope", token=self.admin_token),
                          400, "FOLDER_INVALID")
        self.assert_error(self.api("get", "/admin/cyber/documents?folder_id=999999", token=self.admin_token),
                          404, "FOLDER_NOT_FOUND")
        self.assert_error(self.api("get", "/admin/cyber/documents?q=" + "a" * 201, token=self.admin_token),
                          400, "INVALID_QUERY")
        tree = self.api("get", "/admin/cyber/folders", token=self.admin_token)
        self.assertEqual(tree.data["root_document_count"], 2)
        by_name = {node["name"]: node for node in tree.data["folders"]}
        self.assertEqual((by_name["法律法规"]["document_count"], by_name["其他"]["document_count"]), (1, 1))

    # ---------- permissions/audit/contract ----------
    def test_tc_int_kb_010_permissions_deny_non_admin_and_anonymous(self):
        """US-426,428,437,439 / AC-500-04,502-03,511-01,513-02."""
        folder = self.mk_folder("法律法规").data
        doc = self.put_doc("权限资料", folder_id=folder["id"]).data
        before_audits = AuditLog.objects.count()
        paths = [
            ("get", "/admin/cyber/folders"),
            ("post", "/admin/cyber/folders"),
            ("patch", f"/admin/cyber/folders/{folder['id']}"),
            ("delete", f"/admin/cyber/folders/{folder['id']}?expected_version=1"),
            ("post", f"/admin/cyber/documents/{doc['id']}/rename"),
            ("post", f"/admin/cyber/documents/{doc['id']}/move"),
            ("patch", f"/admin/cyber/documents/{doc['id']}"),
            ("delete", f"/admin/cyber/documents/{doc['id']}"),
            ("get", "/admin/cyber/documents"),
            ("get", "/admin/audit-logs"),
        ]
        for method, path in paths:
            self.assertEqual(self.api(method, path, {"name": "越权", "title": "越权"}, token=self.user_token).status_code,
                             403, (method, path))
        for method, path in [("get", "/admin/cyber/folders"), ("post", "/admin/cyber/folders"),
                             ("post", f"/admin/cyber/documents/{doc['id']}/rename"),
                             ("get", "/admin/audit-logs")]:
            self.assertEqual(self.api(method, path, {"name": "匿名", "title": "匿名"}).status_code, 401, (method, path))
        self.assertEqual(CyberFolder.objects.get(pk=folder["id"]).name, "法律法规")
        self.assertEqual(CyberDocument.objects.get(pk=doc["id"]).title, "权限资料")
        self.assertEqual(AuditLog.objects.count(), before_audits)

    def test_tc_int_kb_011_audit_records_and_admin_query(self):
        """US-439 / AC-513-01,513-02: every write records actor/time/action/object name and admin can query."""
        before = AuditLog.objects.count()
        self.assert_error(self.mk_folder("  "), 400, "FOLDER_INVALID")
        self.assertEqual(AuditLog.objects.count(), before)

        root = self.mk_folder("法律法规").data
        child = self.mk_folder("2026", root["id"]).data
        doc = self.put_doc("法规资料", folder_id=child["id"]).data
        edited = self.patch_doc(doc["id"], {"expected_revision": 1, "title": "法规资料改",
                                            "kind": "GENERAL", "folder_id": str(child["id"])})
        self.assertEqual(edited.status_code, 202, edited.content)
        version = edited.data["version"]
        renamed = self.api("post", f"/admin/cyber/documents/{doc['id']}/rename",
                           {"title": "法规资料新", "expected_version": version}, token=self.admin_token)
        self.assertEqual(renamed.status_code, 200, renamed.content)
        version = renamed.data["version"]
        moved = self.api("post", f"/admin/cyber/documents/{doc['id']}/move",
                         {"folder_id": root["id"], "expected_version": version}, token=self.admin_token)
        self.assertEqual(moved.status_code, 200, moved.content)
        version = moved.data["version"]
        deleted = self.api("delete", f"/admin/cyber/documents/{doc['id']}?expected_version={version}",
                           token=self.admin_token)
        self.assertEqual(deleted.status_code, 200, deleted.content)
        rename_folder = self.api("patch", f"/admin/cyber/folders/{root['id']}",
                                 {"name": "法规库", "expected_version": 1}, token=self.admin_token)
        self.assertEqual(rename_folder.status_code, 200, rename_folder.content)
        move_folder = self.api("patch", f"/admin/cyber/folders/{child['id']}",
                               {"parent_id": None, "expected_version": 1}, token=self.admin_token)
        self.assertEqual(move_folder.status_code, 200, move_folder.content)
        delete_folder = self.api("delete", f"/admin/cyber/folders/{child['id']}?expected_version=2",
                                 token=self.admin_token)
        self.assertEqual(delete_folder.status_code, 200, delete_folder.content)

        expected = [
            ("CYBER_FOLDER_CREATED", "cyber_folder", str(root["id"]), "法律法规"),
            ("CYBER_FOLDER_RENAMED", "cyber_folder", str(root["id"]), "法规库"),
            ("CYBER_FOLDER_MOVED", "cyber_folder", str(child["id"]), "2026"),
            ("CYBER_FOLDER_DELETED", "cyber_folder", str(child["id"]), "2026"),
            ("CYBER_DOCUMENT_UPLOADED", "cyber_document", str(doc["id"]), "法规资料"),
            ("CYBER_DOCUMENT_UPDATED", "cyber_document", str(doc["id"]), "法规资料改"),
            ("CYBER_DOCUMENT_RENAMED", "cyber_document", str(doc["id"]), "法规资料新"),
            ("CYBER_DOCUMENT_MOVED", "cyber_document", str(doc["id"]), "法规资料新"),
            ("CYBER_DOCUMENT_DELETED", "cyber_document", str(doc["id"]), "法规资料新"),
        ]
        for action, object_type, object_id, name in expected:
            log = AuditLog.objects.filter(action=action, object_type=object_type, object_id=object_id).order_by("id").last()
            self.assertIsNotNone(log, action)
            self.assertEqual(log.actor_type, "ADMIN")
            self.assertEqual(log.actor_id, self.admin.pk)
            self.assertEqual(log.actor_label, self.admin.username)
            self.assertEqual(log.result, "SUCCESS")
            self.assertIsNotNone(log.occurred_at)
            self.assertEqual(log.detail.get("name") or log.detail.get("title"), name, action)

        query = self.api("get", "/admin/audit-logs?object_type=cyber_folder&action=CYBER_FOLDER_CREATED",
                         token=self.admin_token)
        self.assertEqual(query.status_code, 200)
        self.assertGreaterEqual(query.data["count"], 1)
        record = next(item for item in query.data["results"] if item["object_id"] == str(root["id"]))
        for key in ("occurred_at", "actor_type", "actor_id", "actor_label", "action", "object_type",
                    "object_id", "result", "detail"):
            self.assertIn(key, record)
        self.assertEqual(record["detail"].get("name"), "法律法规")

    def test_tc_int_kb_012_frontend_api_contract_routes_resolve(self):
        """US-426~439 / contract: cyberApi folder/document calls parse and resolve to Django views."""
        root = Path(__file__).resolve().parents[3]
        source = (root / "frontend/src/shared/api.js").read_text(encoding="utf-8")
        lines = [line.strip() for line in source.splitlines()]
        specs = [
            ("folders", "get", "/admin/cyber/folders", "/admin/cyber/folders"),
            ("createFolder", "post", "/admin/cyber/folders", "/admin/cyber/folders"),
            ("updateFolder", "patch", "/admin/cyber/folders/${id}", "/admin/cyber/folders/${id}"),
            ("deleteFolder", "delete", "/admin/cyber/folders/${id}", "/admin/cyber/folders/${id}"),
            ("renameDocument", "post", "/admin/cyber/documents/${id}/rename", "/admin/cyber/documents/${id}/rename"),
            ("moveDocument", "post", "/admin/cyber/documents/${id}/move", "/admin/cyber/documents/${id}/move"),
            ("remove", "delete", "/admin/cyber/documents/${id}", "/admin/cyber/documents/${id}"),
        ]
        for name, method, template, marker in specs:
            line = next((item for item in lines if item.startswith(f"{name}:")), None)
            self.assertIsNotNone(line, name)
            self.assertIn(f"adminHttp.{method}(", line, name)
            self.assertIn(marker, line, name)
            route = re.sub(r"\$\{[^}]+\}", "1", template)
            view = resolve("/api/v1" + route).func.view_class
            self.assertTrue(hasattr(view, method), (name, route, method))
