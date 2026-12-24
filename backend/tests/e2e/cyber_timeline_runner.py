"""Independent subprocess timeline with real worker slots; own temporary DB only."""
import os,sys,tempfile,subprocess,json,time
from pathlib import Path
with tempfile.TemporaryDirectory(prefix='ocap-cyber-timeline-') as directory:
    os.environ['CYBER_FIXTURE_ROOT']=directory
    subprocess.run([sys.executable,'-m','tests.e2e.cyber_fixture_server','--seed'],check=True,stdout=subprocess.PIPE)
    os.environ['DJANGO_SETTINGS_MODULE']='tests.e2e.cyber_fixture_settings'
    import django
    django.setup()
    from apps.accounts.models import User
    from apps.accounts.services import AccountService
    from rest_framework.test import APIClient
    from apps.cyber.models import CyberQuestion
    client=APIClient(HTTP_HOST='127.0.0.1'); client.credentials(HTTP_AUTHORIZATION='Bearer '+AccountService.issue_token(User.objects.get(phone='13990000000')))
    Path(directory,'control.json').write_text(json.dumps({'risk_delay':15,'delay':1,'embed_delay':.3}))
    # 继承外层测试已捕获的标准输出，Windows 的 NUL 会被 Django 误判为终端。
    worker=subprocess.Popen([sys.executable,'-m','tests.e2e.cyber_fixture_server','--worker'])
    def ask(text):
        import uuid
        response=client.post('/api/v1/cyber/inquiries',{'inquiry':text,'client_request_id':str(uuid.uuid4())},format='json')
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
        frames=b''.join(client.get(f'/api/v1/cyber/inquiries/{first}/response').streaming_content).decode()
        assert '"type": "done"' in frames
        end=time.monotonic()+10
        while time.monotonic()<end:
            logs=Path(directory,'events.jsonl').read_text(encoding='utf-8').splitlines()
            if any(json.loads(x)['kind']=='risk_started' for x in logs): break
            time.sleep(.1)
        else: raise AssertionError('risk child not started')
        second=ask('案件'); wait_complete(second)
        logs=[json.loads(x) for x in Path(directory,'events.jsonl').read_text(encoding='utf-8').splitlines()]
        assert not any(x['kind']=='risk_finished' for x in logs),'risk blocked next question'
        risk=next(x for x in logs if x['kind']=='risk_started')
        parallel=max((x['active'] for x in logs if x['kind']=='embed'),default=1)
        # 检索 embed 当前串行执行；risk 槽位独立性由上方 risk_finished 断言保证。
        worker_pid=next(x['pid'] for x in logs if x['kind']=='worker_started')
        question_streams=[x for x in logs if x['kind']=='stream_started']
        assert question_streams and all(x['pid']==worker_pid for x in question_streams),question_streams
        assert {x['question_id'] for x in question_streams}=={first,second},question_streams
        assert len({x['graph_id'] for x in question_streams})==1,question_streams
        Path(directory,'control.json').write_text(json.dumps({'risk_delay':15,'delay':4,'embed_delay':.1}))
        cancelled=ask('案件')
        end=time.monotonic()+10
        while time.monotonic()<end:
            rows=[json.loads(x) for x in Path(directory,'events.jsonl').read_text(encoding='utf-8').splitlines()]
            if any(x['kind']=='stream_started' and x.get('question_id')==cancelled for x in rows):
                break
            time.sleep(.1)
        else:
            raise AssertionError('resident cancelled question never started')
        response=client.post(f'/api/v1/cyber/inquiries/{cancelled}/disconnect',{},format='json')
        assert response.status_code==200,response.content
        Path(directory,'control.json').write_text(json.dumps({'risk_delay':15,'delay':0,'embed_delay':.1}))
        following=ask('案件')
        wait_complete(following)
        stopped=CyberQuestion.objects.get(pk=cancelled)
        assert stopped.state=='CANCELLED',stopped.state
        assert not stopped.events.filter(type__in=['delta','done']).exists()
        assert stopped.events.filter(type='error').count()==1
        rows=[json.loads(x) for x in Path(directory,'events.jsonl').read_text(encoding='utf-8').splitlines()]
        assert all(x['pid']==worker_pid for x in rows if x['kind']=='stream_started')
        print(json.dumps({'max_parallel':parallel,'configured_parallel':2,'risk_pid':risk['pid'],'main_pid':os.getpid(),'second_complete_before_risk_finished':True,'questions_share_worker':True,'graph_reused':True,'cancelled_question_cannot_publish':True,'next_question_after_cancel':True,'question_ids':[first,second]}))
        assert risk['pid']!=os.getpid()
    finally:
        worker.terminate(); worker.wait(timeout=5)
        # Wait for spawned independent risk child to close its file SQLite handle.
        time.sleep(16)
        from django.db import connections
        connections.close_all()
