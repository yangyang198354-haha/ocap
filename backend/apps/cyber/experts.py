"""MOD-440: immutable capabilities; routing never grants data access."""
from dataclasses import dataclass
from types import MappingProxyType
from .prompts import VERSION
from .finance_intent import FINANCE_DOMAINS


@dataclass(frozen=True)
class ExpertSpec:
    id: str
    domains: tuple
    tools: tuple
    prompt_version: str = VERSION


EXPERTS = MappingProxyType({row.id: row for row in (
    ExpertSpec('coordinator', ('identity',), ('route', 'plan', 'fuse')),
    ExpertSpec('community', ('GENERAL',), ('knowledge',)),
    ExpertSpec('public', ('public_info', 'resolutions'), ('business',)),
    ExpertSpec('finance', FINANCE_DOMAINS, ('business',)),
    ExpertSpec('case', ('CASE',), ('knowledge',)),
    ExpertSpec('legal', ('LAW',), ('knowledge',)),
    ExpertSpec('risk', (), ('reviewed_delivery',)),
)})
