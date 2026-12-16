"""Cancellable pooled HTTP, preserving DNS pinning, TLS hostname and output bounds."""
import asyncio
import ipaddress
import json
import math
import socket
import time
from urllib.parse import urlsplit
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

import httpx

from .providers import ProviderError, response_error, STREAM_WIRE_LIMIT, STREAM_REASONING_LIMIT


class ProviderPool:
    def __init__(self, transport=None):
        self.clients = {}
        self.transport = transport

    def client(self, origin):
        # Separate origins even when they resolve to the same IP (TLS/SNI isolation).
        if origin not in self.clients:
            if len(self.clients) >= 16:
                raise ProviderError('PROVIDER_URL_REJECTED')
            self.clients[origin] = httpx.AsyncClient(
                trust_env=False, follow_redirects=False, transport=self.transport,
                # Preserve a warm connection across retrieval, generation and
                # review. Each request still resolves and validates the host.
                limits=httpx.Limits(max_connections=8, max_keepalive_connections=4, keepalive_expiry=30),
            )
        return self.clients[origin]

    async def aclose(self):
        await asyncio.gather(*(client.aclose() for client in self.clients.values()))
        self.clients.clear()


async def frames(pool, config, allowed, endpoint, payload, *, deadline, streaming=False, files=None):
    parsed = urlsplit(config['base_url'])
    if (not all(config.values()) or parsed.scheme != 'https' or parsed.hostname not in allowed
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ProviderError('PROVIDER_URL_REJECTED')
    try:
        async with asyncio.timeout(max(0, deadline - time.monotonic())):
            dns_started = time.perf_counter()
            addresses = await asyncio.get_running_loop().getaddrinfo(
                parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
            if not addresses or any(not ipaddress.ip_address(row[4][0]).is_global for row in addresses):
                raise ProviderError('PROVIDER_URL_REJECTED')
            yield ('timing', ('provider_dns', time.perf_counter() - dns_started))
            ip = addresses[0][4][0]
            authority = ('[' + ip + ']' if ':' in ip else ip) + ':' + str(parsed.port or 443)
            url = 'https://' + authority + parsed.path.rstrip('/') + endpoint
            client = pool.client((parsed.hostname, parsed.port or 443))
            remaining = max(.001, deadline - time.monotonic())
            headers_started = time.perf_counter()
            first_delta = True
            from .performance import mark_request
            from .runtime import db_call
            await db_call(mark_request,model=config.get('model', ''))
            async with client.stream('POST', url,
                    headers={'Authorization':'Bearer ' + config['api_key'], 'Host':parsed.netloc},
                    json=payload if files is None else None, data=payload if files else None, files=files,
                    extensions={'sni_hostname':parsed.hostname},
                    timeout=httpx.Timeout(min(90, remaining), connect=min(5, remaining))) as response:
                yield ('timing', ('provider_headers', time.perf_counter() - headers_started))
                if response.status_code != 200:
                    delay = None
                    value = response.headers.get('retry-after')
                    try:
                        delay = float(value)
                        if not math.isfinite(delay):
                            delay = None
                    except (ValueError, TypeError):
                        try:
                            date = parsedate_to_datetime(value)
                            if date.tzinfo is None:
                                date = date.replace(tzinfo=timezone.utc)
                            delay = max(0, (date - datetime.now(timezone.utc)).total_seconds())
                        except (ValueError, TypeError, AttributeError, OverflowError):
                            pass
                    raise ProviderError(response_error(response.status_code),
                        retryable=response.status_code in (429,500,502,503,504), retry_after=delay)
                size = count = reasoning_count = 0
                if not streaming:
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > 1024 * 1024:
                            raise ProviderError('PROVIDER_RESPONSE_TOO_LARGE')
                    yield ('json', json.loads(body))
                    return
                async for line in response.aiter_lines():
                    size += len(line.encode('utf-8'))
                    if size > STREAM_WIRE_LIMIT:
                        raise ProviderError('PROVIDER_RESPONSE_TOO_LARGE')
                    if not line.startswith('data:'):
                        continue
                    data = line[5:].strip()
                    if data == '[DONE]':
                        if not count:
                            raise ProviderError('PROVIDER_BAD_RESPONSE')
                        return
                    choices = json.loads(data).get('choices', [])
                    if not choices:
                        continue
                    delta = choices[0].get('delta', {})
                    reasoning = delta.get('reasoning_content')
                    if first_delta and ((isinstance(reasoning, str) and reasoning) or delta.get('content')):
                        first_delta = False
                        yield ('timing', ('provider_first_delta', time.perf_counter() - headers_started))
                    if isinstance(reasoning, str) and reasoning:
                        reasoning_count += len(reasoning)
                        if reasoning_count > STREAM_REASONING_LIMIT:
                            raise ProviderError('PROVIDER_RESPONSE_TOO_LARGE')
                        yield ('thinking', reasoning)
                    content = delta.get('content')
                    if content is None:
                        continue
                    if not isinstance(content, str):
                        raise ProviderError('PROVIDER_BAD_RESPONSE')
                    count += len(content)
                    if count > 8000:
                        raise ProviderError('PROVIDER_RESPONSE_TOO_LARGE')
                    yield ('content', content)
                raise ProviderError('PROVIDER_STREAM_INCOMPLETE')
    except httpx.ConnectTimeout:
        raise ProviderError('PROVIDER_CONNECT_TIMEOUT', retryable=True) from None
    except httpx.ReadTimeout:
        raise ProviderError('PROVIDER_READ_TIMEOUT') from None
    except TimeoutError:
        raise ProviderError('PROVIDER_TIMEOUT') from None
    except ValueError as error:
        # A dispatch checkpoint can reject a cancelled or exhausted job before HTTP.
        if str(error) in ('CANCELLED', 'DEADLINE_EXCEEDED', 'BUDGET_EXHAUSTED'):
            raise
        raise ProviderError('PROVIDER_BAD_RESPONSE') from None
    except (TypeError, KeyError, AttributeError):
        raise ProviderError('PROVIDER_BAD_RESPONSE') from None
    except httpx.ConnectError:
        raise ProviderError('PROVIDER_UNAVAILABLE', retryable=True) from None
    except (httpx.HTTPError, OSError):
        raise ProviderError('PROVIDER_UNAVAILABLE') from None
