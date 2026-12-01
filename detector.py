"""Detección exploratoria de semanas inusuales con Isolation Forest."""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from config import (
    CONTAMINATION,
    COUNT_COLUMN,
    MIN_HISTORY_WEEKS,
    RANDOM_STATE,
    SERIES_COLUMNS,
    WEEK_COLUMN,
)


class AnomalyDetector:
    """Puntúa conteos semanales usando su contexto histórico por serie.

    No requiere etiquetas. Las marcas son candidatos a revisión,
    no confirmaciones de una falla.
    """

    def __init__(
        self,
        contamination: float = CONTAMINATION,
        random_state: int = RANDOM_STATE,
        min_history_weeks: int = MIN_HISTORY_WEEKS,
    ) -> None:
        if not 0 < contamination <= 0.5:
            raise ValueError("contamination debe estar entre 0 y 0.5")

        self.contamination = contamination
        self.random_state = random_state
        self.min_history_weeks = min_history_weeks

    def _build_features(self, weekly_counts: pd.DataFrame) -> pd.DataFrame:
        """Crea variables históricas y completa semanas sin reportes."""
        required = {WEEK_COLUMN, COUNT_COLUMN, *SERIES_COLUMNS}
        missing = required.difference(weekly_counts.columns)

        if missing:
            raise KeyError(
                f"Faltan columnas para detectar anomalías: {sorted(missing)}"
            )

        data = weekly_counts[
            [WEEK_COLUMN, COUNT_COLUMN, *SERIES_COLUMNS]
        ].copy()

        data[WEEK_COLUMN] = pd.to_datetime(
            data[WEEK_COLUMN],
            errors="coerce",
        )
        data[COUNT_COLUMN] = pd.to_numeric(
            data[COUNT_COLUMN],
            errors="coerce",
        )
        data = data.dropna(subset=[WEEK_COLUMN, COUNT_COLUMN])

        if data.empty:
            return pd.DataFrame()

        # Una semana que cruza dos meses puede aparecer en dos filas.
        # Sumamos esas filas para dejar un conteo por semana y serie.
        data = (
            data.groupby(
                [*SERIES_COLUMNS, WEEK_COLUMN],
                dropna=False,
            )[COUNT_COLUMN]
            .sum()
            .reset_index()
        )

        # Completa con cero las semanas sin reportes entre el primer
        # registro y el último de cada máquina, línea y tipo.
        weekly_panels = []

        for _, group in data.groupby(
            SERIES_COLUMNS,
            dropna=False,
            sort=False,
        ):
            group = group.sort_values(WEEK_COLUMN)
            group = group.set_index(WEEK_COLUMN)

            full_index = pd.date_range(
                start=group.index.min(),
                end=group.index.max(),
                freq="W-MON",
            )
            group = group.reindex(full_index)
            group.index.name = WEEK_COLUMN

            for column in SERIES_COLUMNS:
                group[column] = group[column].ffill().bfill()

            group[COUNT_COLUMN] = group[COUNT_COLUMN].fillna(0)
            weekly_panels.append(group.reset_index())

        data = pd.concat(weekly_panels, ignore_index=True)

        # Las variables se calculan usando semanas anteriores para evitar
        # que el conteo actual forme parte de su propia referencia.
        feature_groups = []

        for _, group in data.groupby(
            SERIES_COLUMNS,
            dropna=False,
            sort=False,
        ):
            group = group.sort_values(WEEK_COLUMN).copy()
            previous_count = group[COUNT_COLUMN].shift(1)

            group["Conteo_previo"] = previous_count
            group["Promedio_previo_4s"] = (
                previous_count.rolling(4, min_periods=2).mean()
            )
            group["Desv_previa_4s"] = (
                previous_count.rolling(4, min_periods=2).std().fillna(0)
            )
            group["Cambio_vs_promedio"] = (
                group[COUNT_COLUMN] - group["Promedio_previo_4s"]
            )
            group["Variacion_relativa"] = (
                group["Cambio_vs_promedio"]
                / (group["Promedio_previo_4s"].abs() + 1)
            )
            group["Log_conteo"] = np.log1p(
                group[COUNT_COLUMN].clip(lower=0)
            )

            # Mediana y MAD del historial para la regla de referencia
            # de evaluation.py. Se calculan aquí, sobre el panel completo,
            # porque después del filtro de historial las primeras semanas
            # evaluadas ya no tendrían contexto suficiente.
            group["Mediana_previa_4s"] = (
                previous_count.rolling(4, min_periods=2).median()
            )
            group["MAD_previa_4s"] = previous_count.rolling(
                4,
                min_periods=2,
            ).apply(
                lambda values: float(
                    np.median(np.abs(values - np.median(values)))
                ),
                raw=True,
            )

            group["Semanas_con_historial"] = previous_count.notna().cumsum()

            feature_groups.append(group)

        features = pd.concat(feature_groups, ignore_index=True)

        # Excluye semanas sin suficiente contexto histórico.
        features = features[
            features["Semanas_con_historial"] >= self.min_history_weeks
        ]

        features = features.replace(
            [float("inf"), -float("inf")],
            0,
        )

        return features.dropna(
            subset=[
                "Conteo_previo",
                "Promedio_previo_4s",
                "Cambio_vs_promedio",
            ]
        )

    def detect(
        self,
        weekly_counts: pd.DataFrame,
    ) -> tuple[pd.DataFrame, dict]:
        """Entrena Isolation Forest y devuelve puntuaciones y alertas."""
        features = self._build_features(weekly_counts)

        if len(features) < 10:
            raise ValueError(
                "Se requieren al menos 10 semanas con historial suficiente "
                "para ajustar Isolation Forest. "
                f"Se encontraron {len(features)}. "
                "Amplía el periodo disponible o reduce "
                "MIN_HISTORY_WEEKS."
            )

        feature_columns = [
            "Log_conteo",
            "Conteo_previo",
            "Promedio_previo_4s",
            "Desv_previa_4s",
            "Cambio_vs_promedio",
            "Variacion_relativa",
        ]

        model = IsolationForest(
            contamination=self.contamination,
            random_state=self.random_state,
            n_estimators=200,
        )

        model_features = features[feature_columns].fillna(0)
        model.fit(model_features)

        # Un valor más alto indica una observación más inusual para el modelo.
        features["Puntuacion_anomalia"] = -model.decision_function(
            model_features
        )
        features["Es_alerta"] = model.predict(model_features) == -1

        metadata = {
            "modelo": "IsolationForest",
            "observaciones_evaluadas": int(len(features)),
            "alertas": int(features["Es_alerta"].sum()),
            "contamination": self.contamination,
            "variables": feature_columns,
            "random_state": self.random_state,
        }

        scored_data = features.sort_values(
            "Puntuacion_anomalia",
            ascending=False,
        )

        return scored_data, metadata