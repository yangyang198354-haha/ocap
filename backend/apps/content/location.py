"""发布时按可信代理链提取访问 IP，仅保存城市。

查询协议：https://ipwhois.io/documentation（HTTPS、lang、fields）。
"""
import hashlib
import ipaddress

import requests
from django.conf import settings
from django.core.cache import cache


def publishing_ip(request):
    def parse(value):
        try:
            address = ipaddress.ip_address(value.strip())
            return address.ipv4_mapped if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped else address
        except ValueError:
            return None

    direct = parse(request.META.get("REMOTE_ADDR", ""))
    if direct is None:
        return None
    trusted = {parse(value) for value in settings.TRUSTED_PROXY_ADDRS}
    if direct in trusted:
        # 从服务端一侧开始，逐层跳过明确受信的代理；不相信客户端自填的最左侧地址。
        for value in reversed(request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")):
            hop = parse(value)
            if hop is None:
                return None
            if hop in trusted:
                continue
            return str(hop) if hop.is_global and not hop.is_multicast and not hop.is_reserved else None
        return None
    return str(direct) if direct.is_global and not direct.is_multicast and not direct.is_reserved else None


def publication_city(request):
    if not settings.CONTENT_IP_CITY_LOOKUP_ENABLED:
        return "未知"
    address = publishing_ip(request)
    if not address:
        return "未知"
    key = "content-ip-city:" + hashlib.sha256(address.encode()).hexdigest()
    saved = cache.get(key)
    if saved is not None:
        return saved
    city = "未知"
    try:
        response = requests.get(f"https://ipwho.is/{address}",
                                params={"lang": "zh-CN", "fields": "success,city"},
                                timeout=(1, 2), allow_redirects=False)
        if response.status_code == 200:
            data = response.json()
            value = data.get("city") if isinstance(data, dict) and data.get("success") is True else None
            if isinstance(value, str) and value.strip():
                city = value.strip()[:64]
    except (requests.RequestException, ValueError):
        pass  # 外部定位不可用时不阻塞发布，也不伪造默认城市。
    cache.set(key, city, timeout=60 if city == "未知" else 86400)
    return city
