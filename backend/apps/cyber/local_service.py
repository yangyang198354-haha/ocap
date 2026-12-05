"""Private local inference service; one bounded, disposable model process at a time.

The supervisor never imports ONNX engines. Model processes exit after every request,
so idle memory is released and a hung/native engine can be killed independently.
"""
import base64
import importlib.util
import io
import multiprocessing
import os
from pathlib import Path
import select
import socket
import socketserver
import subprocess
import threading
import time

from .local_client import receive, send

MAX_CHILD_RSS = 640 * 1024 * 1024
HOST_MEMORY_FLOOR = 256 * 1024 * 1024


def memory_available():
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemAvailable:'):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0  # fail closed if the platform cannot report a memory budget


def memory_safe(pid=None):
    if memory_available() < (HOST_MEMORY_FLOOR if pid else MAX_CHILD_RSS + HOST_MEMORY_FLOOR):
        return False
    if pid:
        try:
            for line in Path(f'/proc/{pid}/status').read_text().splitlines():
                if line.startswith('VmRSS:') and int(line.split()[1]) * 1024 > MAX_CHILD_RSS:
                    return False
        except FileNotFoundError:
            pass  # a finished process is reaped by the caller
        except (OSError, ValueError, IndexError):
            return False
    return True


def model_paths():
    asr = Path(os.environ.get("CYBER_ASR_MODEL_DIR", "/nonexistent/ocap-asr"))
    ocr = Path(os.environ.get("CYBER_OCR_MODEL_DIR", "/nonexistent/ocap-ocr"))
    return {"asr": [asr / "model.int8.onnx", asr / "tokens.txt"],
            "ocr": [ocr / "ch_PP-OCRv3_det_infer.onnx", ocr / "ch_PP-OCRv3_rec_infer.onnx", ocr / "ch_ppocr_mobile_v2.0_cls_infer.onnx"]}


def capabilities():
    out = {}
    for kind, paths in model_paths().items():
        package = "sherpa_onnx" if kind == "asr" else "rapidocr_onnxruntime"
        ready = all(p.is_file() and os.access(p, os.R_OK) for p in paths) and importlib.util.find_spec(package) is not None
        if kind == "asr":
            ready = ready and Path(os.environ.get("CYBER_FFMPEG", "/usr/bin/ffmpeg")).is_file()
        out[kind] = {"ready": ready, "state": "MODEL_FILES_READY" if ready else "MODEL_OR_DEPENDENCY_MISSING"}
    return out


def run_engine(kind, data, pipe):
    try:
        os.environ["OMP_NUM_THREADS"] = "1"
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        import numpy as np
        paths = model_paths()[kind]
        if not all(path.is_file() for path in paths):
            pipe.send({"ok": False, "code": "LOCAL_MODEL_MISSING"})
            return
        if kind == "asr":
            from .audio import validate_audio
            validate_audio(data)
            # A list argv, no shell or user-controlled file paths. Bounded decoded output.
            decoded = subprocess.run([os.environ.get("CYBER_FFMPEG", "/usr/bin/ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error",
                                      "-threads", "1", "-protocol_whitelist", "pipe", "-i", "pipe:0", "-t", "61", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"],
                                     input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, check=True)
            if not 0 < len(decoded.stdout) <= 60 * 16000 * 4:
                raise ValueError("AUDIO_LIMIT")
            import sherpa_onnx
            engine = sherpa_onnx.OfflineRecognizer.from_sense_voice(model=str(paths[0]), tokens=str(paths[1]),
                                                                 num_threads=1, use_itn=True, provider="cpu")
            stream = engine.create_stream()
            stream.accept_waveform(16000, np.frombuffer(decoded.stdout, dtype="<f4"))
            engine.decode_stream(stream)
            text = stream.result.text
        else:
            from PIL import Image
            from rapidocr_onnxruntime import RapidOCR
            import cv2
            cv2.setNumThreads(1)
            with Image.open(io.BytesIO(data)) as image:
                if image.width * image.height > 4_000_000:
                    raise ValueError("IMAGE_LIMIT")
                pixels = np.asarray(image.convert("RGB"))[:, :, ::-1].copy()
            engine = RapidOCR(det_model_path=str(paths[0]), rec_model_path=str(paths[1]), cls_model_path=str(paths[2]),
                              intra_op_num_threads=1, inter_op_num_threads=1)
            rows, _ = engine(pixels)
            text = "\n".join(str(row[1]) for row in (rows or []))
        limit = 2000 if kind == "asr" else 200000
        if len(text) > limit:
            raise ValueError("OUTPUT_LIMIT")
        pipe.send({"ok": True, "text": text})
    except Exception:
        pipe.send({"ok": False, "code": "LOCAL_INFERENCE_FAILED"})
    finally:
        pipe.close()


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        process = None
        receiver = None
        acquired = False
        try:
            message = receive(self.request, max_size=1024)
            if not isinstance(message, dict):
                return
            kind = message.get("kind")
            if kind == "health":
                send(self.request, {"ok": True, "capabilities": capabilities()})
                return
            if kind not in ("asr", "ocr"):
                return
            acquired = self.server.slot.acquire(blocking=False)
            if not acquired:
                send(self.request, {"ok": False, "code": "LOCAL_BUSY"})
                return
            if not memory_safe():
                send(self.request, {"ok": False, "code": "LOCAL_RESOURCE_LIMIT"})
                return
            send(self.request, {"ok": True, "accepted": True})
            payload = receive(self.request)
            if not isinstance(payload, dict):
                return
            data = base64.b64decode(payload.get("data", ""), validate=True)
            if not 0 < len(data) <= 10 * 1024 * 1024:
                return
            context = multiprocessing.get_context("spawn")
            receiver, writer = context.Pipe(duplex=False)
            process = context.Process(target=run_engine, args=(kind, data, writer))
            process.start()
            writer.close()
            deadline = time.monotonic() + 35
            while time.monotonic() < deadline:
                if not memory_safe(process.pid):
                    send(self.request, {"ok": False, "code": "LOCAL_RESOURCE_LIMIT"})
                    return
                if receiver.poll(.1):
                    send(self.request, receiver.recv())
                    return
                if select.select([self.request], [], [], 0)[0] and not self.request.recv(1, socket.MSG_PEEK):
                    return  # caller left/cancelled; terminate the isolated inference below
                if not process.is_alive():
                    break
            send(self.request, {"ok": False, "code": "LOCAL_TIMEOUT"})
        except (OSError, ValueError, TypeError, EOFError):
            pass
        finally:
            if process is not None and process.pid is not None:
                if process.is_alive():
                    process.terminate()
                process.join(1)
                if process.is_alive():
                    process.kill()
                    process.join()
            if receiver is not None:
                receiver.close()
            if acquired:
                self.server.slot.release()


class Server(socketserver.ThreadingMixIn, getattr(socketserver, "UnixStreamServer", socketserver.TCPServer)):
    daemon_threads = True
    request_queue_size = 4

    def __init__(self, path):
        self.slot = threading.BoundedSemaphore(1)
        super().__init__(path, Handler)


def serve():
    if not hasattr(socketserver, "UnixStreamServer"):
        raise RuntimeError("LOCAL_REQUIRES_UNIX")
    path = Path(os.environ.get("CYBER_LOCAL_SOCKET", "/run/ocap-cyber/inference.sock"))
    path.parent.mkdir(parents=True, exist_ok=True)
    # Refuse a second instance; do not unlink another process's listening socket.
    if path.exists():
        try:
            with socket.socket(socket.AF_UNIX) as probe:
                probe.connect(str(path))
        except ConnectionRefusedError:
            path.unlink()
        else:
            raise RuntimeError("LOCAL_ALREADY_RUNNING")
    old_mask = os.umask(0o077)
    try:
        with Server(str(path)) as server:
            server.serve_forever()
    finally:
        os.umask(old_mask)
