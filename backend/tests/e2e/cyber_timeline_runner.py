"""Independent subprocess timeline with real worker slots; own temporary DB only."""
import os,sys,tempfile,subprocess,json,time
from pathlib import Path
with tempfile.TemporaryDirectory(prefix='ocap-cyber-timeline-') as directory:
    os.environ['CYBER_FIXTURE_ROOT']=directory
    subprocess.run([sys.executable,'-m','tests.e2e.cyber_fixture_server','--seed'],check=True,stdout=subprocess.DEVNULL)
    os.environ['DJANGO_SETTINGS_MODULE']='tests.e2e.cyber_fixture_settings'
    import django
    django.setup()
    from apps.accounts.models import User
    from apps.accounts.services import AccountService
    from rest_framework.test import APIClient
    from apps.cyber.models import CyberQuestion
    client=APIClient(HTTP_HOST='127.0.0.1'); client.credentials(HTTP_AUTHORIZATION='Bearer '+AccountService.issue_token(User.objects.get(phone='13990000000')))
    Path(directory,'control.json').write_text(json.dumps({'risk_delay':15,'delay':1,'embed_delay':.3}))
    worker=subprocess.Popen([sys.executable,'-m','tests.e2e.cyber_fixture_server','--worker'],stdout=subprocess.DEVNULL)
    def ask(text):
        import uuid
        response=client.post('/api/v1/cyber/questions',{'question':text,'client_request_id':str(uuid.uuid4())},format='json')
        assert response.status_code==201,response.content
        return response.data['id']
    def wait_complete(qid):
        end=time.monotonic()+25
        while time.monotonic()<end:
            q=CyberQuestion.objects.get(pk=qid)
            if q.state=='COMPLETE': return q
            assert q.state not in ['FAILED','CANCELLED'], {'state':q.state,'budget':q.budget,'events':list(q.events.values('type','payload')),'trace':list(q.traces.values('stage','error_code'))}
            time.sleep(.1)
        raise AssertionError('QUESTION timeout')
    try:
        first=ask('案件与法律'); wait_complete(first)
        frames=b''.join(client.get(f'/api/v1/cyber/questions/{first}/stream').streaming_content).decode()
        assert '"type": "done"' in frames
        end=time.monotonic()+10
        while time.monotonic()<end:
            logs=Path(directory,'events.jsonl').read_text(encoding='utf-8').splitlines()
            if any(json.loads(x)['kind']=='risk_started' for x in logs): break
            time.sleep(.1)
        else: raise AssertionError('risk child not started')
        second=ask('什么是赛博'); wait_complete(second)
        logs=[json.loads(x) for x in Path(directory,'events.jsonl').read_text(encoding='utf-8').splitlines()]
        assert not any(x['kind']=='risk_finished' for x in logs),'risk blocked next question'
        risk=next(x for x in logs if x['kind']=='risk_started')
        parallel=max(x['active'] for x in logs if x['kind']=='embed')
        assert parallel==2,parallel
        print(json.dumps({'max_parallel':parallel,'configured_parallel':2,'risk_pid':risk['pid'],'main_pid':os.getpid(),'second_complete_before_risk_finished':True,'question_ids':[first,second]}))
        assert risk['pid']!=os.getpid()
    finally:
        worker.terminate(); worker.wait(timeout=5)
        # Wait for spawned independent risk child to close its file SQLite handle.
        time.sleep(16)
        from django.db import connections
        connections.close_all()
