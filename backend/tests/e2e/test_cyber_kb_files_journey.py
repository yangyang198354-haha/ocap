"""TC-E2E-KB: offline admin journeys for knowledge-base folders and document organization."""
import io
import os
import tempfile
import zipfile
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import tag
from django.utils import timezone

from apps.core.models import AuditLog
from apps.cyber import rag
from apps.cyber.jobs import claim_job, execute_job
from apps.cyber.models import CyberDocument, CyberFolder, CyberJob
from tests.support import ApiTestBase


def docx_bytes(text: str) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("word/document.xml", f'<w:document xmlns:w="urn:word"><w:t>{text}</w:t></w:document>')
    return data.getvalue()


@tag("e2e")
class CyberKbFilesJourneyTests(ApiTestBase):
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
        for target, value in [
            ("apps.cyber.providers.fingerprint", lambda: "test"),
            ("apps.cyber.providers.embed", lambda texts: [[1.0, 0.0] for _ in texts]),
            ("apps.cyber.providers.ocr", lambda *_: "OCR UNIQUE FACT 947"),
        ]:
            mocker = patch(target, side_effect=value)
            mocker.start()
            self.addCleanup(mocker.stop)

    def tearDown(self):
        rag.clear_corpus_cache()
        super().tearDown()

    def folder(self, name, parent_id=None):
        payload = {"name": name}
        if parent_id is not None:
            payload["parent_id"] = parent_id
        return self.api("post", "/admin/cyber/folders", payload, token=self.admin_token)

    def upload_doc(self, title, text, kind="GENERAL", folder_id=None, name="fact.docx"):
        data = {"title": title, "kind": kind}
        if folder_id is not None:
            data["folder_id"] = str(folder_id)
        return self.upload("/admin/cyber/documents",
                           {"file": SimpleUploadedFile(name, docx_bytes(text))}, data, token=self.admin_token)

    def finish_ingest(self):
        job = claim_job()
        self.assertIsNotNone(job)
        self.assertEqual(job.kind, "INGEST")
        execute_job(job.pk)

    def test_tc_e2e_kb_001_folder_tree_document_lifecycle_journey(self):
        """US-426,427,428,429,430,431,432,433,434,435,438 / AC-500-01,500-02,501-01,501-02,502-01,503-01,504-01,504-03,505-01,505-02,506-01,507-01,507-02,508-01,509-01,509-02,512-01,512-02: admin organizes folders and documents end to end."""
        law = self.folder("法律法规")
        self.assertEqual(law.status_code, 201)
        year = self.folder("2026", law.data["id"])
        self.assertEqual(year.status_code, 201)
        temp = self.folder("临时")
        self.assertEqual(temp.status_code, 201)
        temp = temp.data

        created = self.upload_doc("旧标题", "DOCX UNIQUE FACT 941", folder_id=year.data["id"])
        self.assertEqual(created.status_code, 202, created.content)
        doc = created.data
        self.assertEqual((doc["folder_id"], doc["folder_name"], doc["version"]), (year.data["id"], "2026", 1))
        self.assertEqual(str(doc["source_date"]), timezone.localdate().isoformat())
        self.finish_ingest()
        row = CyberDocument.objects.get(pk=doc["id"])
        self.assertEqual((row.state, row.revision, row.version), ("READY", 1, 1))
        self.assertIn("DOCX UNIQUE FACT 941", [hit.text for hit in rag.search("DOCX UNIQUE FACT 941", kind="GENERAL")])

        tree = self.api("get", "/admin/cyber/folders", token=self.admin_token).data
        self.assertEqual(tree["root_document_count"], 0)
        by_name = {node["name"]: node for node in tree["folders"]}
        self.assertEqual(set(by_name), {"法律法规", "临时"})
        self.assertEqual(by_name["法律法规"]["children"][0]["document_count"], 1)
        self.assertEqual(self.api("get", "/admin/cyber/documents?folder_id=root", token=self.admin_token).data["count"], 0)
        self.assertEqual(self.api("get", f"/admin/cyber/documents?folder_id={year.data['id']}&q=旧标题",
                                  token=self.admin_token).data["results"][0]["id"], doc["id"])

        jobs_before = CyberJob.objects.count()
        renamed = self.api("post", f"/admin/cyber/documents/{doc['id']}/rename",
                           {"title": "条例汇编", "expected_version": 1}, token=self.admin_token)
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual((renamed.data["title"], renamed.data["revision"], renamed.data["version"], renamed.data["state"]),
                         ("条例汇编", 1, 2, "READY"))
        self.assertEqual(CyberJob.objects.count(), jobs_before)
        self.assertEqual(rag.search("DOCX UNIQUE FACT 941", kind="GENERAL")[0].title, "条例汇编")

        moved = self.api("post", f"/admin/cyber/documents/{doc['id']}/move",
                         {"folder_id": temp["id"], "expected_version": 2}, token=self.admin_token)
        self.assertEqual(moved.status_code, 200)
        self.assertEqual((moved.data["folder_id"], moved.data["version"]), (temp["id"], 3))
        to_root = self.api("post", f"/admin/cyber/documents/{doc['id']}/move",
                           {"folder_id": None, "expected_version": 3}, token=self.admin_token)
        self.assertEqual(to_root.status_code, 200)
        self.assertIsNone(to_root.data["folder_id"])
        self.assertEqual(to_root.data["version"], 4)
        tree = self.api("get", "/admin/cyber/folders", token=self.admin_token).data
        self.assertEqual(tree["root_document_count"], 1)
        by_name = {node["name"]: node for node in tree["folders"]}
        self.assertEqual(by_name["法律法规"]["children"][0]["document_count"], 0)

        edited = self.api("patch", f"/admin/cyber/documents/{doc['id']}",
                          {"expected_revision": 1, "title": "条例汇编（修订）", "kind": "GENERAL"},
                          token=self.admin_token)
        self.assertEqual(edited.status_code, 202, edited.content)
        self.assertEqual((edited.data["revision"], edited.data["version"], edited.data["state"], edited.data["folder_id"]),
                         (2, 5, "QUEUED", None))
        self.finish_ingest()

        replaced = self.client_for(self.admin_token).patch(
            f"/api/v1/admin/cyber/documents/{doc['id']}",
            {"expected_revision": 2, "title": "条例汇编（替换）", "kind": "GENERAL",
             "folder_id": str(year.data["id"]), "file": SimpleUploadedFile("new.docx", docx_bytes("DOCX UNIQUE FACT 942"))},
            format="multipart")
        self.assertEqual(replaced.status_code, 202, replaced.content)
        self.assertEqual((replaced.data["revision"], replaced.data["version"], replaced.data["folder_id"]),
                         (3, 6, year.data["id"]))
        self.assertEqual(str(replaced.data["source_date"]), timezone.localdate().isoformat())
        self.finish_ingest()
        self.assertEqual(rag.search("DOCX UNIQUE FACT 942", kind="GENERAL")[0].title, "条例汇编（替换）")

        folder_renamed = self.api("patch", f"/admin/cyber/folders/{year.data['id']}",
                                  {"name": "年度法规", "expected_version": 1}, token=self.admin_token)
        self.assertEqual(folder_renamed.status_code, 200)
        self.assertEqual((folder_renamed.data["name"], folder_renamed.data["version"]), ("年度法规", 2))
        self.assertEqual(CyberDocument.objects.get(pk=doc["id"]).folder_id, year.data["id"])
        folder_moved = self.api("patch", f"/admin/cyber/folders/{year.data['id']}",
                                {"parent_id": None, "expected_version": 2}, token=self.admin_token)
        self.assertEqual(folder_moved.status_code, 200)
        self.assertIsNone(folder_moved.data["parent_id"])
        tree = self.api("get", "/admin/cyber/folders", token=self.admin_token).data
        self.assertEqual({node["name"] for node in tree["folders"]}, {"临时", "法律法规", "年度法规"})

        blocked = self.api("delete", f"/admin/cyber/folders/{year.data['id']}?expected_version=3",
                           token=self.admin_token)
        self.assert_error(blocked, 409, "FOLDER_NOT_EMPTY")
        deleted_doc = self.api("delete", f"/admin/cyber/documents/{doc['id']}?expected_version=6",
                               token=self.admin_token)
        self.assertEqual(deleted_doc.status_code, 200)
        self.assertEqual(rag.search("DOCX UNIQUE FACT 942", kind="GENERAL"), [])
        deleted_folder = self.api("delete", f"/admin/cyber/folders/{year.data['id']}?expected_version=3",
                                  token=self.admin_token)
        self.assertEqual(deleted_folder.status_code, 200)
        self.assertEqual(self.api("delete", f"/admin/cyber/folders/{temp['id']}?expected_version=1",
                                  token=self.admin_token).status_code, 200)
        tree = self.api("get", "/admin/cyber/folders", token=self.admin_token).data
        self.assertEqual({node["name"] for node in tree["folders"]}, {"法律法规"})

        legacy = CyberDocument.objects.create(title="遗留旧资料", kind="LAW", state="READY", active=True)
        root_list = self.api("get", "/admin/cyber/documents?folder_id=root", token=self.admin_token)
        legacy_row = next(row for row in root_list.data["results"] if row["id"] == legacy.pk)
        self.assertEqual((legacy_row["title"], legacy_row["kind"], legacy_row["state"], legacy_row["folder_id"],
                          legacy_row["version"]), ("遗留旧资料", "LAW", "READY", None, 1))

        audits = self.api("get", "/admin/audit-logs?object_type=cyber_document&action=CYBER_DOCUMENT_RENAMED",
                          token=self.admin_token)
        self.assertEqual(audits.status_code, 200)
        self.assertGreaterEqual(audits.data["count"], 1)
        self.assertEqual(audits.data["results"][0]["detail"]["title"], "条例汇编")
        actions = set(AuditLog.objects.values_list("action", flat=True))
        for action in ("CYBER_FOLDER_CREATED", "CYBER_FOLDER_RENAMED", "CYBER_FOLDER_MOVED", "CYBER_FOLDER_DELETED",
                       "CYBER_DOCUMENT_UPLOADED", "CYBER_DOCUMENT_UPDATED", "CYBER_DOCUMENT_RENAMED",
                       "CYBER_DOCUMENT_MOVED", "CYBER_DOCUMENT_DELETED"):
            self.assertIn(action, actions)

    def test_tc_e2e_kb_002_permissions_conflicts_and_search_audit_journey(self):
        """US-437,439,436 / AC-510-01,510-02,511-01,511-02,511-03,513-01,513-02: non-admin denial, stale conflicts, cycle and audit query."""
        a = self.folder("A").data
        a1 = self.folder("A1", a["id"]).data
        doc = self.upload_doc("法规条例", "LEGAL FACT 741", folder_id=a["id"]).data
        self.finish_ingest()
        before = (CyberFolder.objects.count(), CyberDocument.objects.count(), AuditLog.objects.count())

        denied = [
            ("post", "/admin/cyber/folders", {"name": "越权"}),
            ("patch", f"/admin/cyber/folders/{a['id']}", {"name": "越权", "expected_version": 1}),
            ("delete", f"/admin/cyber/folders/{a['id']}?expected_version=1", {}),
            ("post", f"/admin/cyber/documents/{doc['id']}/rename", {"title": "越权", "expected_version": 1}),
            ("post", f"/admin/cyber/documents/{doc['id']}/move", {"folder_id": None, "expected_version": 1}),
            ("get", "/admin/audit-logs", {}),
        ]
        for method, path, payload in denied:
            self.assertEqual(self.api(method, path, payload, token=self.user_token).status_code, 403, (method, path))
        self.assertEqual((CyberFolder.objects.count(), CyberDocument.objects.count(), AuditLog.objects.count()), before)
        for method, path in [("get", "/admin/cyber/folders"), ("post", "/admin/cyber/folders"),
                             ("post", f"/admin/cyber/documents/{doc['id']}/rename"),
                             ("get", "/admin/audit-logs")]:
            self.assertEqual(self.api(method, path, {"name": "匿名", "title": "匿名"}).status_code, 401)

        cycle = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                         {"parent_id": a1["id"], "expected_version": 1}, token=self.admin_token)
        self.assert_error(cycle, 400, "FOLDER_CYCLE")
        stale_folder = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                                {"name": "过期", "expected_version": 9}, token=self.admin_token)
        self.assert_error(stale_folder, 409, "REVISION_CONFLICT")
        renamed = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                           {"name": "A-新", "expected_version": 1}, token=self.admin_token)
        self.assertEqual(renamed.status_code, 200)
        stale_again = self.api("patch", f"/admin/cyber/folders/{a['id']}",
                               {"name": "再次过期", "expected_version": 1}, token=self.admin_token)
        self.assert_error(stale_again, 409, "REVISION_CONFLICT")
        stale_doc = self.api("post", f"/admin/cyber/documents/{doc['id']}/rename",
                             {"title": "过期标题", "expected_version": 9}, token=self.admin_token)
        self.assert_error(stale_doc, 409, "REVISION_CONFLICT")
        self.assertEqual(CyberFolder.objects.get(pk=a["id"]).name, "A-新")
        self.assertEqual(CyberDocument.objects.get(pk=doc["id"]).title, "法规条例")

        filtered = self.api("get", f"/admin/cyber/documents?folder_id={a['id']}&q=条例", token=self.admin_token)
        self.assertEqual([row["id"] for row in filtered.data["results"]], [doc["id"]])
        empty = self.api("get", f"/admin/cyber/documents?folder_id={a['id']}&q=没有匹配", token=self.admin_token)
        self.assertEqual(empty.data["results"], [])
        self.assertEqual(self.api("get", f"/admin/cyber/documents?folder_id={a1['id']}",
                                  token=self.admin_token).data["count"], 0)

        audit = self.api("get", "/admin/audit-logs?object_type=cyber_document&action=CYBER_DOCUMENT_UPLOADED",
                         token=self.admin_token)
        self.assertEqual(audit.status_code, 200)
        self.assertGreaterEqual(audit.data["count"], 1)
        record = audit.data["results"][0]
        self.assertEqual((record["actor_type"], record["action"], record["object_type"]),
                         ("ADMIN", "CYBER_DOCUMENT_UPLOADED", "cyber_document"))
        self.assertEqual(record["detail"]["title"], "法规条例")
