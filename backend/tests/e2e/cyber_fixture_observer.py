"""Fixture-only observer: preserve actual HTTP and SSE response bytes unchanged."""
import json
from tests.e2e.cyber_fixture_provider import record
class TimelineMiddleware:
    def __init__(self,get_response): self.get_response=get_response
    def __call__(self,request):
        response=self.get_response(request)
        if '/cyber/' not in request.path: return response
        record('http',path=request.path,method=request.method,status=response.status_code)
        if getattr(response,'streaming',False):
            original=response.streaming_content
            def observe():
                pending=''
                for chunk in original:
                    pending+=chunk.decode('utf-8') if isinstance(chunk,bytes) else chunk
                    while '\n\n' in pending:
                        frame,pending=pending.split('\n\n',1)
                        if frame.startswith('data: '):
                            event=json.loads(frame[6:]); data=event.get('data',{})
                            record('sse',path=request.path,seq=event['seq'],type=event['type'],stage=data.get('stage'),status=data.get('status'),code=data.get('code'),outcome=data.get('outcome'))
                    yield chunk
            response.streaming_content=observe()
        elif request.method=='POST' and request.path.endswith('/cyber/inquiries'):
            try:
                data=json.loads(response.content)
                record('question_created',question=data.get('id'),session=data.get('meditation_id'))
            except (ValueError,AttributeError): pass
        return response
