"""Preparación y agregación de los datos para visualización."""

import pandas as pd

from config import DATE_COLUMN as CONFIG_DATE_COLUMN
from config import SERIES_COLUMNS


class AnomalyPreprocessor:
    """Limpia los datos validados y los agrega en conteos semanales
    por las columnas de serie definidas en config.SERIES_COLUMNS."""

    DATE_COLUMN = CONFIG_DATE_COLUMN
    GROUP_COLUMNS = SERIES_COLUMNS

    def preprocess(self, data: pd.DataFrame) -> pd.DataFrame:
        prepared_data = data.copy()

        # Sin fecha no se puede ubicar en el tiempo: se descarta.
        prepared_data = prepared_data.dropna(
            subset=[self.DATE_COLUMN]
        )

        # Normaliza variantes de escritura en las categorías: sin esto,
        # "Condicion basica" y "CONDICION BASICA" formarían series
        # separadas con historiales más débiles. Las cadenas que quedan
        # vacías tras la limpieza se tratan como dato faltante.
        for column in self.GROUP_COLUMNS:
            prepared_data[column] = (
                prepared_data[column]
                .astype("string")
                .str.strip()
                .str.replace(r"\s+", " ", regex=True)
                .str.upper()
            )
            prepared_data[column] = prepared_data[column].mask(
                prepared_data[column] == ""
            )

        prepared_data[self.GROUP_COLUMNS] = prepared_data[
            self.GROUP_COLUMNS
        ].fillna("Sin dato")

        # "Semana" = lunes de inicio de la semana ISO de cada reporte.
        prepared_data["Semana"] = (
            prepared_data[self.DATE_COLUMN]
            .dt.to_period("W")
            .dt.start_time
        )

        # "Mes" se deriva de la fecha real, no del inicio de semana:
        # una semana que cruza dos meses reparte sus reportes
        # correctamente entre ambos.
        prepared_data["Mes"] = (
            prepared_data[self.DATE_COLUMN]
            .dt.to_period("M")
        )

        # Cuenta reportes por semana, mes y cada combinación
        # máquina/línea/tipo. Incluir "Mes" además de "Semana" divide
        # las semanas frontera en dos filas, una por mes.
        weekly_counts = (
            prepared_data
            .groupby(["Semana", "Mes", *self.GROUP_COLUMNS])
            .size()
            .reset_index(name="Cantidad")
        )

        return weekly_counts