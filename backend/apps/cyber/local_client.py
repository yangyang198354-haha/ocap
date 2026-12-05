"""Bounded Unix-socket client. No model code or weights load in web workers."""
import base64
import json
import os
import socket
import struct

MAX_MESSAGE = 15 * 1024 * 1024


def receive(connection, max_size=MAX_MESSAGE):
    def exact(size):
        out = bytearray()
        while len(out) < size:
            part = connection.recv(min(65536, size - len(out)))
            if not part:
                raise ValueError("LOCAL_DISCONNECTED")
            out.extend(part)
        return bytes(out)
    length = struct.unpack("!I", exact(4))[0]
    if not 0 < length <= max_size:
        raise ValueError("LOCAL_MESSAGE_LIMIT")
    return json.loads(exact(length))


def send(connection, message):
    data = json.dumps(message, ensure_ascii=False).encode()
    if len(data) > MAX_MESSAGE:
        raise ValueError("LOCAL_MESSAGE_LIMIT")
    connection.sendall(struct.pack("!I", len(data)) + data)


def call(kind, data=b"", timeout=40):
    if not hasattr(socket, "AF_UNIX"):
        raise OSError("LOCAL_REQUIRES_UNIX")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(timeout)
        connection.connect(os.environ.get("CYBER_LOCAL_SOCKET", "/run/ocap-cyber/inference.sock"))
        # Negotiate a slot before allocating/transferring a large base64 payload.
        send(connection, {"kind": kind})
        if kind != "health":
            admission = receive(connection, max_size=1024)
            if not isinstance(admission, dict) or not admission.get("accepted"):
                return admission
            send(connection, {"data": base64.b64encode(data).decode()})
        return receive(connection)


def infer(kind, data):
    from .providers import ProviderError
    if len(data) > 10 * 1024 * 1024:
        raise ProviderError("LOCAL_INPUT_LIMIT")
    try:
        result = call(kind, data)
    except (OSError, ValueError, TypeError, struct.error):
        raise ProviderError("LOCAL_UNAVAILABLE") from None
    if not isinstance(result, dict) or not result.get("ok"):
        code = result.get("code") if isinstance(result, dict) else None
        raise ProviderError(code if code in ("LOCAL_BUSY", "LOCAL_TIMEOUT", "LOCAL_MODEL_MISSING", "LOCAL_EMPTY_TEXT", "LOCAL_RESOURCE_LIMIT") else "LOCAL_UNAVAILABLE")
    text = result.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > (2000 if kind == "asr" else 200000):
        raise ProviderError("LOCAL_EMPTY_TEXT")
    return text.strip()


def local_status():
    try:
        result = call("health", timeout=2)
        if isinstance(result, dict) and result.get("ok"):
            return result["capabilities"]
    except (OSError, ValueError, TypeError, KeyError, struct.error):
        pass
    return {kind: {"ready": False, "state": "SERVICE_UNAVAILABLE"} for kind in ("asr", "ocr")}
