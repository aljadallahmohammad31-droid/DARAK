import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('APP_ENV', 'test')
os.environ.setdefault('AUTH_MODE', 'dev')
os.environ.setdefault('DATA_FILE', str(ROOT.parents[1] / 'site' / 'data' / 'oga-2026-10.js'))
os.environ.setdefault('SEMANTIC_FILE', str(ROOT / 'semantic' / 'semantic_layer.json'))
os.environ.setdefault('APP_DB_PATH', ':memory:')
os.environ.setdefault('AI_PROVIDER', 'none')
