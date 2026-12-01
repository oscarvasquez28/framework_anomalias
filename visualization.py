"""Generación de gráficas exploratorias del análisis de anomalías."""

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


class ExploratoryVisualizer:
    """Genera las gráficas de salida en formato PNG."""

    def plot_weekly_frequency(
        self,
        weekly_counts: pd.DataFrame,
        output_path: Path,
    ) -> None:
        # Suma todos los equipos/tipos para obtener el total por semana;
        # las filas de semanas frontera (divididas por "Mes") vuelven
        # a unirse al agrupar solo por "Semana".
        weekly_totals = (
            weekly_counts
            .groupby("Semana")["Cantidad"]
            .sum()
            .sort_index()
        )

        figure, axis = plt.subplots(figsize=(12, 5))
        axis.plot(weekly_totals.index, weekly_totals.values)

        # Formato día/mes/año; sin esto matplotlib etiqueta en ISO.
        axis.xaxis.set_major_formatter(
            mdates.DateFormatter("%d/%m/%Y")
        )
        figure.autofmt_xdate()

        axis.set_title("Reportes de anomalías por semana")
        axis.set_xlabel("Semana")
        axis.set_ylabel("Cantidad de reportes")
        axis.grid(True, alpha=0.3)

        figure.tight_layout()
        figure.savefig(output_path, dpi=150)
        plt.close(figure)

    def plot_machine_month_heatmap(
        self,
        weekly_counts: pd.DataFrame,
        output_path: Path,
    ) -> None:
        monthly_data = weekly_counts.copy()

        # Identifica cada equipo como "Línea / Máquina" para el eje Y.
        monthly_data["Equipo"] = (
            monthly_data["Linea"].astype(str)
            + " / "
            + monthly_data["Maquina"].astype(str)
        )

        monthly_counts = (
            monthly_data
            .groupby(["Equipo", "Mes"])["Cantidad"]
            .sum()
            .reset_index()
        )

        # Solo los 10 equipos con más reportes para que sea legible.
        top_equipment = (
            monthly_counts
            .groupby("Equipo")["Cantidad"]
            .sum()
            .nlargest(10)
            .index
        )

        monthly_counts = monthly_counts[
            monthly_counts["Equipo"].isin(top_equipment)
        ]

        # Pivot: filas = equipo, columnas = mes, celdas = reportes.
        # fillna(0) cubre combinaciones equipo/mes sin reportes.
        heatmap_data = monthly_counts.pivot(
            index="Equipo",
            columns="Mes",
            values="Cantidad",
        ).fillna(0)

        # Las columnas quedan como Period ordenado cronológicamente;
        # solo se cambia la etiqueta visible a mm/aaaa.
        heatmap_data.columns = heatmap_data.columns.strftime("%m/%Y")

        figure, axis = plt.subplots(figsize=(16, 6))
        sns.heatmap(heatmap_data, cmap="YlOrRd", ax=axis)

        axis.set_title("Reportes por equipo y mes")
        axis.set_xlabel("Mes")
        axis.set_ylabel("Línea / máquina")

        figure.tight_layout()
        figure.savefig(output_path, dpi=150)
        plt.close(figure)