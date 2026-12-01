"""Exportación de resultados tabulares y resumen reproducible."""

import json
from pathlib import Path

import pandas as pd


class ReportGenerator:
    """Guarda tablas y resúmenes en la carpeta de salida."""

    def save(
        self,
        output_dir: Path,
        scored_data: pd.DataFrame,
        alerts: pd.DataFrame,
        model_summary: dict,
        evaluation_summary: dict,
    ) -> dict[str, Path]:
        """Escribe resultados y devuelve las rutas de los archivos."""
        output_dir.mkdir(parents=True, exist_ok=True)

        paths = {
            "scores": output_dir / "semanas_puntuadas.csv",
            "alerts": output_dir / "alertas_para_revision.csv",
            "summary": output_dir / "resumen_modelos.json",
            "report": output_dir / "resumen_ejecutivo.md",
        }

        scored_data.to_csv(paths["scores"], index=False)
        alerts.to_csv(paths["alerts"], index=False)

        combined_summary = {
            "modelo": model_summary,
            "comparacion": evaluation_summary,
        }

        paths["summary"].write_text(
            json.dumps(
                combined_summary,
                ensure_ascii=False,
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )

        report_lines = [
            "# Análisis exploratorio de anomalías",
            "",
            f"- Semanas evaluadas: "
            f"{model_summary['observaciones_evaluadas']}",
            f"- Alertas de Isolation Forest: "
            f"{model_summary['alertas']}",
            f"- Alertas de referencia: "
            f"{evaluation_summary['alertas_referencia']}",
            f"- Alertas en común: "
            f"{evaluation_summary['alertas_en_comun']}",
            f"- Alertas con solo variables de cambio: "
            f"{evaluation_summary['alertas_solo_cambio']} "
            f"(en común con el modelo principal: "
            f"{evaluation_summary['alertas_en_comun_solo_cambio']})",
            "",
            "## Interpretación y uso",
            (
                "Las alertas son observaciones inusuales para priorizar "
                "una revisión. No confirman una falla física ni su causa. "
                "La comparación es descriptiva porque no hay etiquetas "
                "históricas confirmadas."
            ),
            "",
            "## Archivos generados",
            f"- `{paths['scores'].name}`: puntuaciones y variables históricas.",
            f"- `{paths['alerts'].name}`: alertas con explicación legible.",
            f"- `{paths['summary'].name}`: parámetros y resumen de comparación.",
        ]

        paths["report"].write_text(
            "\n".join(report_lines) + "\n",
            encoding="utf-8",
        )

        return paths