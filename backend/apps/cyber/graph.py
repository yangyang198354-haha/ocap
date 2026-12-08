"""MOD-456: real graph controls each stage and each fixed-plan delegation."""
from typing import TypedDict, Annotated
import operator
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
    task_index: int
    batch_results: Annotated[list, operator.add]


@dataclass
class RunContext:
    nodes: dict
    snapshot: object
    user: object = None
    budget: object = None


def build_graph(nodes, has_task):
    graph=StateGraph(GraphState,context_schema=RunContext)
    for name in nodes:
        def invoke(state: GraphState, runtime: Runtime[RunContext], name=name):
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
                runtime.context.nodes[name]()
            return {'tick':state.get('tick',0)+1,**runtime.context.snapshot()}
        graph.add_node(name,invoke)
    for left,right in [(START,'route'),('route','plan'),('plan','retrieve'),('retrieve','expert'),('expert','dispatch'),('delegate','collect'),('collect','dispatch'),('fuse','review'),('review','publish'),('publish',END)]:
        graph.add_edge(left,right)
    graph.add_conditional_edges('dispatch',lambda state:[Send('delegate',{'task_index':index}) for index in state['ready_task_ids']] if state.get('ready_task_ids') else 'fuse',{'delegate':'delegate','fuse':'fuse'})
    return graph.compile()


def run_graph(nodes, has_task, *, snapshot, user, budget):
    with tracing_context(enabled=False):
        build_graph(nodes,has_task).invoke({'tick':0},context=RunContext(nodes,snapshot,user,budget),config={'callbacks':[],'recursion_limit':32,'max_concurrency':budget.max_parallel})
