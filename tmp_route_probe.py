import os, sys, time, traceback
sys.path.insert(0, r'C:\Users\yanggyan\MyProject\OCAP\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.test_settings')
import django
django.setup()
from unittest.mock import patch
from apps.cyber.routing import route
from apps.cyber.contracts import Budget

with patch('apps.cyber.providers.chat', return_value='INVALID_PRIVATE_MARKER'):
    try:
        route('中房什么时候退场', {}, Budget(time.monotonic() + 30))
    except Exception as error:
        print('TYPE', type(error).__name__, '| STR', repr(str(error)))
        traceback.print_exc()
