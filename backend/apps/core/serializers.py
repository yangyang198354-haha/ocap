from rest_framework.response import Response


def page_response(qs, request, serializer_cls, **context) -> Response:
    try:
        page = max(int(request.query_params.get("page", 1)), 1)
        page_size = min(max(int(request.query_params.get("page_size", 20)), 1), 100)
    except (TypeError, ValueError):
        page, page_size = 1, 20
    count = qs.count()
    rows = qs[(page - 1) * page_size: page * page_size]
    data = serializer_cls(rows, many=True, context=context).data
    return Response({"count": count, "page": page, "page_size": page_size, "results": data})


def participant_page(rows, params):
    """未指定分页参数的旧客户端继续获取完整名单。"""
    if "page_size" not in params and "page" not in params:
        return rows, {}
    try:
        page = max(1, int(params.get("page", 1)))
        size = min(100, max(1, int(params.get("page_size", 32))))
    except (ValueError, TypeError):
        page, size = 1, 32
    total = len(rows) if isinstance(rows, list) else rows.count()
    start = min((page - 1) * size, total)
    return rows[start:start + size], {"count": total, "page": page, "page_size": size}
