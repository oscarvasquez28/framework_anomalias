"""Configuración central del pipeline de análisis de anomalías."""

from pathlib import Path

PROJECT_DIR = Path(__file__).parent
DATA_DIR = PROJECT_DIR / "data" / "input"
OUTPUT_DIR = PROJECT_DIR / "output"

DATE_COLUMN = "Fecha Inicio"
AREA_COLUMN = "Área de la anomalía"
LINE_COLUMN = "Linea"
MACHINE_COLUMN = "Maquina"
ANOMALY_TYPE_COLUMN = "Tipo de anomalía"

# Columnas conservadas tras la anonimización; el resto (Empleado,
# Folio, QR, etc.) contiene datos personales y se descarta.
REQUIRED_COLUMNS = [
    DATE_COLUMN,
    AREA_COLUMN,
    LINE_COLUMN,
    MACHINE_COLUMN,
    ANOMALY_TYPE_COLUMN,
]

WEEK_COLUMN = "Semana"
COUNT_COLUMN = "Cantidad"

CONTAMINATION = 0.05
RANDOM_STATE = 42
MIN_HISTORY_WEEKS = 4

SERIES_COLUMNS = [
    MACHINE_COLUMN,
    LINE_COLUMN,
    ANOMALY_TYPE_COLUMN,
]