import importlib.util
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "gizi.db"
_s = importlib.util.spec_from_file_location("p02", ROOT / "pipeline" / "02_bersihkan_tkpi.py")
import sys
sys.path.insert(0, str(ROOT / "pipeline"))
_m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)
BATAS = _m.BATAS
