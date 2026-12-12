"""File-SQLite subprocess probes; real graph/ORM/jobs, external model only substituted."""
import os, sys, tempfile, subprocess, json, threading, time
from pathlib import Path

def main():
    with tempfile.TemporaryDirectory(prefix='ocap-lg-d003-') as directory:
        os.environ['CYBER_FIXTURE_ROOT']=directory
        subprocess.run([sys.executable,'-m','tests.e2e.cyber_fixture_server','--seed'],check=True,stdout=subprocess.DEVNULL)
        os.environ['DJANGO_SETTINGS_MODULE']='tests.e2e.cyber_fixture_settings'
        import django
        django.setup()
        from apps.cyber import providers
        from apps.cyber.jobs import claim_job, execute_job
        from apps.cyber.models import CyberQuestion
        from apps.accounts.models import User
        from apps.accounts.services import AccountService
        from rest_framework.test import APIClient
        from unittest.mock import patch
        import uuid
        client=APIClient(HTTP_HOST='127.0.0.1')
        client.credentials(HTTP_AUTHORIZATION='Bearer '+AccountService.issue_token(User.objects.get(phone='13990000000')))
        original_chat=providers.chat; original_stream=providers.chat_stream
        lock=threading.Lock(); active=0; maximum=0; events=[]; serial=False
        def chat(messages):
            if messages[0]['content'].startswith('只输出JSON'):
                actions=[{'action':'case','domain':'CASE','query':'历史案件','task_id':'t1'},{'action':'legal','domain':'LAW','query':'法律规定','task_id':'t2'}]
                if serial: actions[1]['depends_on']=['t1']
                else: actions.append({'action':'recent','domain':'public_info','query':'','task_id':'t3'})
                return json.dumps({'actions':actions})
            return original_chat(messages)
        def stream(messages, *, budget):
            nonlocal active,maximum
            if 'evidence_packet' not in messages[1]['content']:
                # 意图分类也走流式，转发给既有分类器假实现，且不计入专家并发观测。
                yield providers.chat(messages)
                return
            name=messages[0]['content'].split('专家')[0]
            with lock:
                active+=1;maximum=max(maximum,active);events.append(('start',name,time.monotonic(),json.loads(messages[1]['content'])))
            try:
                time.sleep(.3)
                text=''.join(original_stream(messages,budget=budget))
                if 'evidence_packet' in messages[1]['content']:
                    from tests.cyber_contract_helpers import response
                    text=response(messages,text)
                yield text
            finally:
                with lock:events.append(('end',name,time.monotonic(),json.loads(messages[1]['content'])));active-=1
        def ask():
            from apps.cyber.routing import _CLASSIFIER_CACHE
            _CLASSIFIER_CACHE.clear()  # 每次 ask 重新走分类器，避免缓存掩盖串并行差异。
            response=client.post('/api/v1/cyber/questions',{'question':'案件与法律','client_request_id':str(uuid.uuid4())},format='json')
            assert response.status_code==201,response.status_code
            job=claim_job('QUESTION');execute_job(job.pk)
            q=CyberQuestion.objects.get(pk=response.data['id'])
            assert q.state=='COMPLETE',list(q.events.values('type','payload'))
            assert q.orchestration['published']
            facts=list(q.events.filter(type='process').values_list('payload',flat=True))
            assert facts[-1]['kind']=='terminal'
            completed=[x for x in facts if x['kind']=='task' and x['status'] in ('COMPLETE','NO_EVIDENCE')]
            assert {x['task_id'] for x in completed}==({'t1','t2'} if serial else {'t1','t2','t3'})
            tools=[x for x in facts if x['kind']=='tool' and x.get('skill')]
            assert tools and all(x.get('task_id') and x['attempt']==1 for x in tools)
            assert all(x['request_id']==str(q.pk) for x in facts)

            assert all(t['status'] in ('COMPLETE','NO_EVIDENCE') for t in q.orchestration['tasks']),(q.orchestration['tasks'])
            frames=b''.join(client.get(f'/api/v1/cyber/questions/{q.pk}/stream').streaming_content).decode()
            assert '"type": "done"' in frames
            return q
        with patch.object(providers,'chat',side_effect=chat),patch.object(providers,'chat_stream',side_effect=stream):
            ask();assert maximum==2,maximum
            serial=True;events.clear();maximum=0
            ask();assert maximum==1,maximum
        law_start=next(e for e in events if e[0]=='start' and '法律规定' in json.dumps(e[3],ensure_ascii=False))
        assert law_start[3]['dependency_results'][0]['status']=='COMPLETE'
        print(json.dumps({'parallel_max':2,'configured_max':2,'dependency_max':maximum,'dependency_after_predecessor':True}))
        from django.db import connections
        connections.close_all()

if __name__=='__main__':main()
