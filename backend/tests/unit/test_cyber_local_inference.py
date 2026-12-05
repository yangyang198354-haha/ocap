import io
import json
import os
from pathlib import Path
import socket
import struct
import tempfile
import threading
import sys
import wave
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import patch, Mock
from django.test import SimpleTestCase

from apps.cyber import local_client
from apps.cyber.providers import ProviderError


class LocalInferenceTests(SimpleTestCase):
    @skipUnless(hasattr(__import__('socketserver'), 'UnixStreamServer'), 'Unix socket service is exercised by Linux CI and Pi validation')
    def test_socket_health_and_busy_are_real_local_io_without_loading_models(self):
        from apps.cyber.local_service import Server
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory)/'local.sock')
            with patch.dict(os.environ,{'CYBER_LOCAL_SOCKET':path}), Server(path) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    with patch('apps.cyber.local_service.capabilities',return_value={'asr':{'ready':True},'ocr':{'ready':False}}):
                        self.assertTrue(local_client.local_status()['asr']['ready'])
                    server.slot.acquire()
                    try:
                        with self.assertRaisesRegex(ProviderError,'LOCAL_BUSY'):
                            local_client.infer('asr',b'bounded audio')
                    finally:server.slot.release()
                finally:server.shutdown();thread.join(3)

    def test_protocol_rejects_oversized_frame_before_reading_body(self):
        stream=io.BytesIO(struct.pack('!I',local_client.MAX_MESSAGE+1))
        connection=SimpleNamespace(recv=lambda n: stream.read(min(n,1)))
        with self.assertRaisesRegex(ValueError,'LOCAL_MESSAGE_LIMIT'):
            local_client.receive(connection)

    def test_unknown_service_errors_and_empty_asr_fail_without_exposing_details(self):
        for response in [{'ok':False,'code':'credential secret traceback'},{'ok':True,'text':''},{'ok':True,'text':'a'*2001},[]]:
            with patch.object(local_client,'call',return_value=response),self.assertRaises(ProviderError) as error:
                local_client.infer('asr',b'input')
            self.assertNotIn('secret',str(error.exception))

    def test_engine_accepts_only_fixed_ffmpeg_argv_and_16k_mono_samples(self):
        from apps.cyber.local_service import run_engine
        audio=io.BytesIO()
        with wave.open(audio,'wb') as output:
            output.setparams((1,2,48000,0,'NONE','not compressed'));output.writeframes(b'\0\0'*480)
        pipe=Mock();engine=Mock();engine.create_stream.return_value.result.text='本地测试'
        sherpa=SimpleNamespace(OfflineRecognizer=SimpleNamespace(from_sense_voice=Mock(return_value=engine)))
        numpy=SimpleNamespace(frombuffer=Mock(return_value=[0.]))
        with tempfile.TemporaryDirectory() as directory:
            paths=[Path(directory)/'model.int8.onnx',Path(directory)/'tokens.txt']
            for path in paths:path.write_bytes(b'test')
            with patch('apps.cyber.local_service.model_paths',return_value={'asr':paths}),patch.dict(sys.modules,{'numpy':numpy,'sherpa_onnx':sherpa}),patch('apps.cyber.local_service.subprocess.run',return_value=SimpleNamespace(stdout=b'\0'*640)) as process:
                run_engine('asr',audio.getvalue(),pipe)
            argv=process.call_args.args[0]
            self.assertEqual(argv[argv.index('-ar')+1],'16000')
            self.assertEqual(argv[argv.index('-ac')+1],'1')
            self.assertNotIn('shell',process.call_args.kwargs)
            pipe.send.assert_called_once_with({'ok':True,'text':'本地测试'})
