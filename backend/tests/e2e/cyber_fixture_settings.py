"""Local-only IFC-447 settings. Imported by real worker child processes too."""
from config.test_settings import *
from pathlib import Path
import tempfile
FIXTURE_ROOT = Path(os.environ.get('CYBER_FIXTURE_ROOT', str(Path(tempfile.gettempdir()) / 'ocap-cyber-browser')))
FIXTURE_ROOT.mkdir(exist_ok=True)
os.environ['CYBER_PRIVATE_ROOT'] = str(FIXTURE_ROOT / 'private')
DATABASES['default']['NAME'] = str(FIXTURE_ROOT / 'fixture.sqlite3')
DATABASES['default']['OPTIONS'] = {'timeout': 30, 'transaction_mode': 'IMMEDIATE'}
ALLOWED_HOSTS = ['127.0.0.1', 'localhost']
DEBUG = True
from tests.e2e.cyber_fixture_provider import install
install()


MIDDLEWARE = ['tests.e2e.cyber_fixture_observer.TimelineMiddleware', *MIDDLEWARE]
