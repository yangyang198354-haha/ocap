"""MOD-440: immutable capabilities; routing never grants data access."""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class ExpertSpec:
    id: str
    domains: tuple
    tools: tuple
    prompt_version: str = 'cyber-contract-1'


EXPERTS = MappingProxyType({row.id: row for row in (
    ExpertSpec('coordinator', ('identity',), ('route', 'plan', 'fuse')),
    ExpertSpec('community', ('GENERAL',), ('knowledge',)),
    ExpertSpec('public', ('public_info', 'resolutions', 'finance_summary', 'my_claims'), ('business',)),
    ExpertSpec('case', ('CASE',), ('knowledge',)),
    ExpertSpec('legal', ('LAW',), ('knowledge',)),
    ExpertSpec('risk', (), ('reviewed_delivery',)),
)})
