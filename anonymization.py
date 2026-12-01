"""Anonimización: reduce el dataset a las columnas permitidas."""

import pandas as pd

from config import REQUIRED_COLUMNS


class DataAnonymizer:
    """Descarta columnas con datos personales (Empleado, Folio, QR, etc.)
    conservando únicamente las definidas en config.REQUIRED_COLUMNS."""

    def anonymize(self, data: pd.DataFrame) -> pd.DataFrame:
        # Falla explícito si el CSV no trae alguna columna necesaria.
        missing_columns = [
            column for column in REQUIRED_COLUMNS
            if column not in data.columns
        ]

        if missing_columns:
            raise KeyError(
                f"Columnas requeridas faltantes: {missing_columns}"
            )

        reduced_data = data[REQUIRED_COLUMNS].copy()
        return reduced_data
