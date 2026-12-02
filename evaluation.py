"""Comparación descriptiva de alertas sin etiquetas confirmadas."""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from config import CONTAMINATION, RANDOM_STATE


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
            "Mediana_previa_4s",
            "MAD_previa_4s",
        }
        missing = required.difference(scored_data.columns)

        if missing:
            raise KeyError(
                f"Faltan columnas para evaluar: {sorted(missing)}"
            )

        result = scored_data.copy()

        # La mediana y el MAD ya vienen calculados sobre el historial
        # completo de cada serie (ver detector.py); aquí solo se aplica
        # la regla de decisión.
        # El factor 1.4826 pone el MAD en una escala comparable con la
        # desviación estándar si los datos fueran aproximadamente normales.
        # El mínimo de 1 evita marcar cambios diminutos cuando MAD vale cero.
        threshold = np.maximum(
            3 * 1.4826 * result["MAD_previa_4s"].fillna(0),
            1,
        )

        result["Es_alerta_referencia"] = (
            (result["Cantidad"] - result["Mediana_previa_4s"]).abs() > threshold
        ).fillna(False)

        # Análisis de sensibilidad: un segundo Isolation Forest usa solo
        # variables de cambio respecto al propio historial, sin nivel
        # absoluto. Si las alertas del modelo principal no dependieran
        # del volumen de cada máquina, ambas configuraciones deberían
        # señalar observaciones parecidas.
        change_model = IsolationForest(
            contamination=CONTAMINATION,
            random_state=RANDOM_STATE,
            n_estimators=200,
        )
        change_features = result[
            ["Cambio_vs_promedio", "Variacion_relativa"]
        ].fillna(0)
        change_model.fit(change_features)
        result["Es_alerta_solo_cambio"] = (
            change_model.predict(change_features) == -1
        )

        model_flags = result["Es_alerta"].astype(bool)
        reference_flags = result["Es_alerta_referencia"].astype(bool)
        change_flags = result["Es_alerta_solo_cambio"].astype(bool)

        intersection = int((model_flags & reference_flags).sum())
        union = int((model_flags | reference_flags).sum())
        change_intersection = int((model_flags & change_flags).sum())
        change_union = int((model_flags | change_flags).sum())

        summary = {
            "observaciones": int(len(result)),
            "alertas_isolation_forest": int(model_flags.sum()),
            "alertas_referencia": int(reference_flags.sum()),
            "alertas_en_comun": intersection,
            "jaccard_alertas": (
                round(intersection / union, 3)
                if union
                else None
            ),
            "alertas_solo_cambio": int(change_flags.sum()),
            "alertas_en_comun_solo_cambio": change_intersection,
            "jaccard_solo_cambio": (
                round(change_intersection / change_union, 3)
                if change_union
                else None
            ),
            "nota": (
                "Comparación descriptiva sin etiquetas confirmadas. "
                "El acuerdo entre métodos no demuestra que las alertas "
                "sean anomalías reales."
            ),
        }

        return result, summary