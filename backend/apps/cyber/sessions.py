"""MOD-442: verified provenance and non-renewable original context lifetimes."""
import json
from django.db.models import Prefetch
from django.utils import timezone
from .models import CyberEvent, CyberQuestion, CyberSession
from .permissions import require_eligible
from .skills import validate_sources


def turn_sources(row):
    saved = row.context.get('source_refs')
    if saved:
        return saved
    if hasattr(row, 'answer_events'):
        return next((e.payload.get('sources', []) for e in row.answer_events if e.type == 'sources'), [])
    return next((p.get('sources', []) for p in row.events.filter(type='sources').values_list('payload', flat=True)), [])


def approved_text(events):
    # Older answers can have a privacy revision after the initial deltas.
    parts = []
    for event in events:
        if event.type == 'revision':
            parts = [event.payload.get('text', '')]
        elif event.type == 'delta':
            parts.append(event.payload.get('text', ''))
    return ''.join(parts)


def valid_turn(user, row, *, delivery_sources=None):
    require_eligible(user)
    if row.expires_at <= timezone.now():
        return False
    dependencies = row.context.get('origin_question_ids', [])
    originals = list(CyberQuestion.objects.filter(pk__in=dependencies, user=user, session_id=row.session_id))
    if len(originals) != len(set(dependencies)):
        return False
    try:
        # A delivery must validate the exact event under lock, even during preview.
        # Avoid reloading the same chunks and media a second time for the context.
        if delivery_sources is not None:
            validate_sources(user, delivery_sources, lock=True)
            saved = row.context.get('source_refs')
            if saved and saved != delivery_sources:
                validate_sources(user, saved)
        else:
            validate_sources(user, turn_sources(row))
        for original in originals:
            validate_sources(user, turn_sources(original))
        return True
    except ValueError:
        return False


def load_context(user, session_id, *, limit=8):
    require_eligible(user)
    if not CyberSession.objects.filter(pk=session_id, user=user).exists():
        return {}
    context = {'turns': [], 'entities': [], 'time': None, 'source_refs': [], 'origin_question_ids': [], 'expires_at': None, 'actions': []}
    events = CyberEvent.objects.filter(type__in=['sources', 'delta', 'revision']).only(
        'question_id', 'type', 'payload').order_by('seq')
    rows = CyberQuestion.objects.filter(user=user, session_id=session_id, state='COMPLETE').order_by(
        '-created_at', '-id').prefetch_related(Prefetch('events', events, to_attr='answer_events'))
    for row in rows[:min(limit, 8)]:
        if not valid_turn(user, row):
            continue
        previous = json.loads(json.dumps(context))
        text = approved_text(row.answer_events)
        # 最近一轮也要保留：摘要与来源按预算裁剪，而不是整轮丢弃。
        sources = turn_sources(row)
        turn = {'origin_question_id': str(row.pk), 'question': row.question, 'text': text[:600],
                'source_refs': sources[:5], 'actions': row.context.get('actions', [])}
        if len(json.dumps(context, ensure_ascii=False)) + len(json.dumps(turn, ensure_ascii=False)) > 8000:
            break
        context['turns'].append(turn)
        if 'agent_state' not in context and row.orchestration.get('react'):
            state=row.orchestration['react']
            context['agent_state']={'state':state['state'],'gaps':state['gaps'],
                'stop_reason':state['stop_reason'],'origin_question_id':str(row.pk)}
        context['origin_question_ids'].extend([str(row.pk), *row.context.get('origin_question_ids', [])])
        context['source_refs'].extend(sources)
        expires = row.context.get('expires_at') or row.expires_at.isoformat()
        context['expires_at'] = min(context['expires_at'] or expires, expires)
        if not context['actions']:
            context['actions'] = row.context.get('actions', [])
            context['time'] = row.context.get('time')
        for entity in row.context.get('entities', []):
            entity = {**entity, 'label': str(entity.get('label', ''))[:80]}
            if entity not in context['entities'] and len(context['entities']) < 10:
                context['entities'].append(entity)
        context['source_refs'] = context['source_refs'][:10]
        if len(json.dumps(context, ensure_ascii=False)) > 8000:
            context = previous
            break
    context['origin_question_ids'] = list(dict.fromkeys(context['origin_question_ids']))
    context['turns'].reverse()
    return context


def prepare_context(row, context, sources):
    """Called in the publication transaction with the locked row and validated sources."""
    requested = list(dict.fromkeys(context.get('origin_question_ids', [])))
    originals = list(CyberQuestion.objects.filter(pk__in=requested, user=row.user, session_id=row.session_id, state='COMPLETE'))
    if len(originals) != len(requested) or any(not valid_turn(row.user, original) for original in originals):
        raise ValueError('SOURCE_REVOKED')
    # Keep inherited sources revocable even when a later turn uses only its parent.
    dependencies = list(dict.fromkeys(requested + [
        origin for original in originals for origin in original.context.get('origin_question_ids', [])
    ]))
    actions = context.get('actions', [])[:4]
    ids = {source['source_id'] for source in sources}
    entities = context.get('entities')
    if entities is None:
        entities = [{'label': action['query'][:100], 'source_id': next(iter(ids)) if len(ids) == 1 else None,
                     'origin_question_id': str(row.pk)} for action in actions if action.get('query')]
    # Only locally produced, source-verified entities may enter subsequent routes.
    entities = [entity for entity in entities if entity.get('source_id') in ids and
                entity.get('origin_question_id') == str(row.pk)][:10]
    expires = min([row.expires_at] + [original.expires_at for original in originals])
    data = {'entities': entities, 'time': next((a['time'] for a in actions if a.get('time')), None), 'actions': actions,
            'source_refs': sources, 'origin_question_ids': dependencies, 'expires_at': expires.isoformat()}
    row.context = data
    row.expires_at = expires
