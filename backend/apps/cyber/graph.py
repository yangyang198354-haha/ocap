"""MOD-456: real graph controls each stage and each fixed-plan delegation."""
from typing import TypedDict, Annotated
import operator
from functools import lru_cache, wraps
from langgraph.types import Send
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from dataclasses import dataclass
from langgraph.runtime import Runtime


class GraphState(TypedDict, total=False):
    tick: int
    plan: object
    ready_task_ids: list
    results: dict
    candidate: str
    citations: list
    outcome: str
    direct: bool
    needs_retrieval: bool
    single_finished: bool
    task_index: int
    batch_results: Annotated[list, operator.add]


@dataclass
class RunContext:
    nodes: dict
    snapshot: object
    user: object = None
    budget: object = None


def guarded_node(function, *, name):
    @wraps(function)
    def invoke(state, runtime):
        from .runtime import current_execution
        execution = current_execution.get()
        audit = runtime.context.budget.audit
        from contextlib import nullcontext
        stage = 'expert' if name in ('delegate', 'dispatch', 'collect', 'assess') else name
        task = None
        actor = 'coordinator'
        if name == 'delegate':
            task = getattr(audit, 'tasks', {}).get(state['task_index'])
            if task:
                actor = task.expert
        operation = audit.operation(name, stage=stage, task_id=task.id if task else None, actor=actor) if audit else nullcontext()
        from .contracts import current_budget
        token = current_budget.set(runtime.context.budget)
        from .observability import scope
        observation = scope.get()
        observation_token = scope.set((observation[0], observation[1], stage, task.id if task else None)) if observation else None
        try:
            with runtime.context.budget.measure_sql(), operation:
                if execution:
                    with execution.node():
                        return function(state, runtime)
                return function(state, runtime)
        finally:
            current_budget.reset(token)
            if observation_token is not None:
                scope.reset(observation_token)
    return invoke


def build_graph(nodes, has_task):
    graph=StateGraph(GraphState,context_schema=RunContext)
    for name in nodes:
        def invoke(state: GraphState, runtime: Runtime[RunContext], name=name):
            from django.db import close_old_connections
            close_old_connections()
            runtime.context.budget.check()
            if name=='delegate':
                from .contracts import current_budget
                from django.db import close_old_connections
                token=current_budget.set(runtime.context.budget)
                from .observability import scope
                observation_token=scope.set(scope.get())
                try:
                    with tracing_context(enabled=False):
                        return {'batch_results':[runtime.context.nodes[name](state['task_index'])]}
                finally:
                    current_budget.reset(token)
                    scope.reset(observation_token)
                    close_old_connections()
            if name=='collect':
                runtime.context.nodes[name](state.get('batch_results',[]))
            else:
                runtime.context.nodes.get(name, lambda: None)()
            return {'tick':state.get('tick',0)+1,**runtime.context.snapshot()}
        graph.add_node(name,guarded_node(invoke, name=name))
    for left,right in [(START,'route'),('route','plan'),('retrieve','expert'),('expert','dispatch'),('delegate','collect'),('assess','dispatch'),('fuse','review'),('review','publish'),('publish',END)]:
        graph.add_edge(left,right)
    graph.add_conditional_edges('collect', lambda state: 'fuse' if state.get('single_finished') else 'assess',
                                {'fuse': 'fuse', 'assess': 'assess'})
    def after_plan(state):
        # 直出与澄清不检索；确需证据的计划才进检索阶段。
        if state.get('direct') or state.get('outcome') == 'CLARIFY':
            return 'review'
        if state.get('needs_retrieval') is False:
            return 'expert'
        return 'retrieve'
    graph.add_conditional_edges('plan', after_plan, {'review':'review','retrieve':'retrieve','expert':'expert'})
    graph.add_conditional_edges('dispatch',lambda state:[Send('delegate',{'task_index':index}) for index in state['ready_task_ids']] if state.get('ready_task_ids') else 'fuse',{'delegate':'delegate','fuse':'fuse'})
    return graph.compile()


@lru_cache(maxsize=1)
def compiled_graph():
    # Nodes use RunContext, so this graph contains no per-question closures/state.
    return build_graph(dict.fromkeys(('route','plan','retrieve','expert','dispatch',
                                     'delegate','collect','assess','fuse','review','publish')), None)


def run_graph(nodes, has_task, *, snapshot, user, budget):
    from .runtime import current_execution
    execution = current_execution.get()
    graph = compiled_graph()
    context = RunContext(nodes,snapshot,user,budget)
    config = {'callbacks':[],'recursion_limit':64,'max_concurrency':budget.max_parallel}
    with tracing_context(enabled=False):
        if execution:
            execution.call(graph.ainvoke({'tick':0}, context=context, config=config))
        else:
            graph.invoke({'tick':0}, context=context, config=config)
