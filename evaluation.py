"""Comparación descriptiva de alertas sin etiquetas confirmadas."""

import numpy as np
import pandas as pd

from config import SERIES_COLUMNS, WEEK_COLUMN


class ModelEvaluator:
    """Compara Isolation Forest con una referencia robusta por historial.

    Como no hay etiquetas confirmadas, el acuerdo entre métodos es
    descriptivo; no equivale a precisión, recall ni F1.
    """

    def compare(
        self,
        scored_data: pd.DataFrame,
    ) -> tuple[pd.DataFrame, dict]:
        """Agrega una alerta de referencia y calcula el acuerdo entre métodos."""
        required = {
            "Es_alerta",
            "Cantidad",
            *SERIES_COLUMNS,
            WEEK_COLUMN,
        }
        missing = required.difference(scored_data.columns)

        if missing:
            raise KeyError(
                f"Faltan columnas para evaluar: {sorted(missing)}"
            )

        result = scored_data.copy()
        result = result.sort_values(
            [*SERIES_COLUMNS, WEEK_COLUMN]
        ).copy()

        # Series alineadas al índice original para guardar los valores
        # históricos calculados para cada fila.
        median_values = pd.Series(
            index=result.index,
            dtype="float64",
        )
        mad_values = pd.Series(
            index=result.index,
            dtype="float64",
        )

        # Calcula mediana y MAD usando solo semanas anteriores de la misma
        # combinación máquina/línea/tipo de anomalía.
        for _, group in result.groupby(
            SERIES_COLUMNS,
            dropna=False,
            sort=False,
        ):
            previous_count = group["Cantidad"].shift(1)

            median_values.loc[group.index] = (
                previous_count.rolling(4, min_periods=2).median()
            )

            mad_values.loc[group.index] = previous_count.rolling(
                4,
                min_periods=2,
            ).apply(
                lambda values: float(
                    np.median(np.abs(values - np.median(values)))
                ),
                raw=True,
            )

        result["Mediana_previa_4s"] = median_values
        result["MAD_previa_4s"] = mad_values

        # El factor 1.4826 pone el MAD en una escala comparable con la
        # desviación estándar si los datos fueran aproximadamente normales.
        # El mínimo de 1 evita marcar cambios diminutos cuando MAD vale cero.
        threshold = np.maximum(
            3 * 1.4826 * mad_values.fillna(0),
            1,
        )

        result["Es_alerta_referencia"] = (
            (result["Cantidad"] - median_values).abs() > threshold
        ).fillna(False)

        model_flags = result["Es_alerta"].astype(bool)
        reference_flags = result["Es_alerta_referencia"].astype(bool)

        intersection = int((model_flags & reference_flags).sum())
        union = int((model_flags | reference_flags).sum())

        summary = {
            "observaciones": int(len(result)),
            "alertas_isolation_forest": int(model_flags.sum()),
            "alertas_referencia": int(reference_flags.sum()),
            "alertas_en_comun": intersection,
            "jaccard_alertas": (
                round(intersection / union, 3)
                if union
                else 1.0
            ),
            "nota": (
                "Comparación descriptiva sin etiquetas confirmadas. "
                "El acuerdo entre métodos no demuestra que las alertas "
                "sean anomalías reales."
            ),
        }

        return result, summary