"""MOD-460 / IFC-463: bounded single-supervisor diagnostic export."""
import json
import os
import sys
from datetime import timedelta, datetime, timezone as datetime_timezone
from pathlib import Path
from django.utils import timezone
from .models import CyberTrace

def _root():
    from django.conf import settings
    root=Path(os.environ.get('CYBER_PRIVATE_ROOT',str(settings.BASE_DIR/'var'/'cyber')))/'observability'
    if root.is_symlink() or root.parent.is_symlink():raise OSError('EXPORT_IO_FAILED')
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    os.chmod(root,0o700)
    return root

def prune_observability_logs(now=None):
    now=now or timezone.now();root=_root()
    files=sorted(root.glob('events-*.ndjson'),key=lambda p:p.name)
    for p in files:
        if p.is_symlink():raise OSError('EXPORT_IO_FAILED')
        try:created=datetime.strptime(p.stem[7:],'%Y%m%d%H%M%S%f').replace(tzinfo=datetime_timezone.utc).timestamp()
        except ValueError:created=p.stat().st_mtime
        if min(created,p.stat().st_mtime)<(now-timedelta(days=30)).timestamp():p.unlink()
    files=sorted(root.glob('events-*.ndjson'),key=lambda p:p.name)
    for p in files[:-8]:p.unlink()

def export_diagnostics(*,after_id=None,limit=100):
    if not 1<=limit<=100:raise ValueError('EXPORT_LIMIT')
    root=_root();cursor=root/'cursor.json'
    prune_observability_logs()
    if cursor.is_symlink():raise OSError('EXPORT_IO_FAILED')
    if after_id is None:
        try:
            after_id=json.loads(cursor.read_text())['after_id']
            if type(after_id) is not int or after_id<0:raise ValueError()
        except (OSError,ValueError,KeyError,TypeError):
            after_id=CyberTrace.objects.order_by('-pk').values_list('pk',flat=True).first() or 0
            print('EXPORT_CURSOR_RESET',file=sys.stderr)
    rows=CyberTrace.objects.filter(pk__gt=after_id,question__expires_at__gt=timezone.now(),created_at__gte=timezone.now()-timedelta(days=30)).order_by('pk')[:limit]
    for row in rows:
        # Export only our validated details, never raw old trace names or text.
        if row.details:
            from .observability import diagnostic_details
            detail=diagnostic_details(row.details)
            if not detail:
                after_id=row.pk
                continue
            data=json.dumps({'trace_id':row.pk,'question_id':str(row.question_id),'time':row.created_at.isoformat(),'attempt':row.details.get('attempt'),**detail},ensure_ascii=False)+'\n'
            files=sorted(root.glob('events-*.ndjson'),key=lambda p:p.name)
            target=files[-1] if files and files[-1].stat().st_size+len(data.encode())<=8*1024*1024 else root/('events-'+timezone.now().strftime('%Y%m%d%H%M%S%f')+'.ndjson')
            if target.is_symlink():raise OSError('EXPORT_IO_FAILED')
            if target not in files and len(files)>=8:files[0].unlink()
            with target.open('a',encoding='utf-8') as f:
                os.chmod(target,0o600);f.write(data);f.flush();os.fsync(f.fileno())
        after_id=row.pk
    tmp=root/'cursor.tmp'
    if tmp.is_symlink():raise OSError('EXPORT_IO_FAILED')
    tmp.write_text(json.dumps({'after_id':after_id}));os.chmod(tmp,0o600);os.replace(tmp,cursor)
    prune_observability_logs()
    return after_id

def flush_diagnostics():
    try:export_diagnostics()
    except Exception:print('EXPORT_IO_FAILED',file=sys.stderr)
