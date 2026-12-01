"""Validación de calidad de datos y conversión de tipos."""

import pandas as pd

from config import REQUIRED_COLUMNS


class DataValidator:
    """Convierte la fecha a datetime y genera un reporte de calidad
    (totales, fechas inválidas, duplicados y valores faltantes)."""

    DATE_COLUMN = "Fecha Inicio"

    def validate(self, data: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
        validated_data = data.copy()

        # Las fechas vienen como dd/mm/yy; errors="coerce" marca las
        # que no se puedan interpretar como NaT para contarlas después.
        validated_data[self.DATE_COLUMN] = pd.to_datetime(
            validated_data[self.DATE_COLUMN],
            dayfirst=True,
            errors="coerce",
        )

        # Los valores faltantes se reportan solo en las columnas que el
        # pipeline usa; el resto se descarta en la anonimización y su
        # calidad no afecta el análisis.
        quality_columns = [
            column for column in REQUIRED_COLUMNS
            if column in validated_data.columns
        ]
        missing_values = {
            column: int(count)
            for column, count in validated_data[quality_columns].isna().sum().items()
        }

        # Reporte de calidad: los duplicados solo se reportan,
        # no se eliminan (pueden ser re-reportes legítimos). Al correr
        # sobre los datos crudos, un duplicado es un registro idéntico
        # en todas sus columnas, no solo en las del análisis.
        report = {
            "total_registros": len(validated_data),
            "fechas_invalidas": int(
                validated_data[self.DATE_COLUMN].isna().sum()
            ),
            "filas_duplicadas": int(validated_data.duplicated().sum()),
            "valores_faltantes": missing_values,
        }

        return validated_data, report