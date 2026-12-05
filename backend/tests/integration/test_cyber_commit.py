"""Actual autocommit database failure before first SSE delta."""
import uuid
from unittest.mock import patch
from django.test import TransactionTestCase,tag
from django.db import connection,DatabaseError,transaction
from rest_framework.test import APIClient
from apps.accounts.models import User
from apps.accounts.services import AccountService
from apps.registry.models import RegistryUnit
from apps.residency.models import Membership
from apps.cyber.models import CyberQuestion,CyberEvent


@tag('integration')
class CyberCommitTests(TransactionTestCase):
    def test_tc_int_025_delivery_autocommit_failure_before_delta(self):
        """US-416 / AC-440-02: DB autocommit persistence failure closes before handoff."""
        user=User.objects.create(account_no='8999999999',phone='13999999999')
        unit=RegistryUnit.objects.create(specific_part='cyber-commit')
        Membership.objects.create(user=user,unit=unit,role='OWNER',source='REGISTRY')
        question=CyberQuestion.objects.create(user=user,question='fact',notice_version='2026-12-04',client_request_id=uuid.uuid4(),state='COMPLETE')
        CyberEvent.objects.create(question=question,seq=1,type='delta',payload={'text':'PRIVATE CANDIDATE'})
        client=APIClient();client.credentials(HTTP_AUTHORIZATION='Bearer '+AccountService.issue_token(user))
        response=client.get(f'/api/v1/cyber/questions/{question.pk}/stream')
        self.assertTrue(connection.get_autocommit())
        # Promote this single autocommit UPDATE to a real transaction at the DB boundary,
        # so its SQL executes successfully but DB commit fails before save returns.
        calls=[]
        def fail_commit(execute,sql,params,many,context):
            if sql.startswith('UPDATE "cyber_cyberevent"'):
                calls.append(sql)
                with patch.object(connection,'commit',side_effect=DatabaseError('injected COMMIT failure')):
                    with transaction.atomic():
                        return execute(sql,params,many,context)
            return execute(sql,params,many,context)
        with connection.execute_wrapper(fail_commit):
            output=b''.join(response.streaming_content)
        self.assertEqual(len(calls),1)
        self.assertIn(b'STREAM_FAILED',output)
        self.assertNotIn(b'PRIVATE CANDIDATE',output)
