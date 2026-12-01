"""Explicaciones legibles para priorizar la revisión de alertas."""

import pandas as pd

from config import (
    ANOMALY_TYPE_COLUMN,
    COUNT_COLUMN,
    LINE_COLUMN,
    MACHINE_COLUMN,
)


class AnomalyInterpreter:
    """Añade contexto histórico legible sin atribuir causas al modelo."""

    def interpret(self, scored_data: pd.DataFrame) -> pd.DataFrame:
        """Devuelve las alertas con una explicación para su revisión."""
        if "Es_alerta" not in scored_data.columns:
            raise KeyError("Falta la columna 'Es_alerta' en los resultados")

        alerts = scored_data[scored_data["Es_alerta"]].copy()

        if alerts.empty:
            alerts["Interpretacion"] = pd.Series(dtype="object")
            return alerts

        alerts["Diferencia_vs_promedio"] = (
            alerts[COUNT_COLUMN] - alerts["Promedio_previo_4s"]
        )

        def describe(row: pd.Series) -> str:
            count = float(row[COUNT_COLUMN])
            mean = float(row["Promedio_previo_4s"])
            difference = float(row["Diferencia_vs_promedio"])
            direction = "por encima" if difference > 0 else "por debajo"

            if bool(row.get("Es_alerta_referencia", False)):
                agreement = "También la señala la regla de referencia."
            else:
                agreement = "La regla de referencia no la señala."

            return (
                f"{row[MACHINE_COLUMN]} (línea {row[LINE_COLUMN]}), "
                f"{row[ANOMALY_TYPE_COLUMN]}: {count:g} reportes, "
                f"{abs(difference):g} {direction} del promedio de las "
                f"cuatro semanas previas ({mean:.2f}). "
                f"{agreement} Revisar con el área responsable."
            )

        alerts["Interpretacion"] = alerts.apply(describe, axis=1)

        return alerts.sort_values(
            "Puntuacion_anomalia",
            ascending=False,
        )