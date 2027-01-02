"""Schedule independent reads. Analysis remains gated by graph dependencies."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from threading import BoundedSemaphore

from django.db import connection, connections

from .runtime import current_execution


# Two resident questions share a small worker. Lend at most one extra thread
# across the process, without queueing another question behind it.
_extra_reader = BoundedSemaphore(1)


def fixed_law(specs, roots, question):
    if len(specs) != 3 or len(roots) != 2:
        return None
    if {specs[i].expert for i in roots} != {'public', 'case'}:
        return None
    if any(specs[i].completion != 'EVIDENCE_ONLY' for i in roots):
        return None
    ids = {specs[i].id for i in roots}
    for i, task in enumerate(specs):
        if (task.skill == 'legal_knowledge' and task.on_failure == 'continue'
                and task.action.query == question.strip('？?。 ')
                and set(task.depends_on) == ids):
            return i
    return None


def retrieve_roots(tasks, specs, retrieve, budget, question, prefetched, audit):
    roots = [i for i, task in enumerate(specs) if not task.depends_on]
    evidence = [dict(action=a, expert=e, materials=[], sources=[], error=None, deferred=True)
                for a, e in tasks]
    law = fixed_law(specs, roots, question)
    dual = getattr(current_execution.get(), 'question_limit', 1) == 2
    parallel = (len(roots) > 1 and budget.max_parallel >= 2
                and connection.vendor != 'sqlite' and (not dual or law is not None))
    if not parallel or not _extra_reader.acquire(blocking=False):
        for i in roots:
            evidence[i] = retrieve(tasks[i])
        return evidence

    try:
        prefetch = law is not None and budget.tool_remaining >= 5
        # The main thread can start the known law read once its public read
        # finishes. Never start a dependent model call in this lane.
        other = next((i for i in roots if specs[i].expert == 'case'), roots[-1])

        def read_one():
            try:
                return retrieve(tasks[other])
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='cyber-read') as pool:
            future = pool.submit(copy_context().run, read_one)
            for i in roots:
                if i != other:
                    evidence[i] = retrieve(tasks[i])
            if prefetch and budget.can_start(calls=2, reserve=3, seconds=35):
                prefetched[specs[law].id] = retrieve(tasks[law])
                audit.decision('retrieve', 'law_prefetched', task_id=specs[law].id)
            evidence[other] = future.result()
        return evidence
    finally:
        _extra_reader.release()
