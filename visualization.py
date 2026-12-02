"""Generación de gráficas exploratorias del análisis de anomalías."""

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


class ExploratoryVisualizer:
    """Genera las gráficas de salida en formato PNG."""

    @staticmethod
    def _fill_empty_weeks(weekly_totals: pd.Series) -> pd.Series:
        # Completa con cero las semanas sin ningún reporte dentro del
        # rango. Sin esto no existen en el eje: la línea conectaría los
        # huecos como si nada pasara y, en la gráfica de alertas, los
        # puntos de esas semanas no se dibujarían.
        full_range = pd.date_range(
            weekly_totals.index.min(),
            weekly_totals.index.max(),
            freq="W-MON",
        )
        return weekly_totals.reindex(full_range, fill_value=0)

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
        weekly_totals = self._fill_empty_weeks(weekly_totals)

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

        # Identifica cada equipo por su línea para el eje Y.
        monthly_data["Equipo"] = monthly_data["Linea"].astype(str)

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

        axis.set_title("Reportes por línea y mes")
        axis.set_xlabel("Mes")
        axis.set_ylabel("Línea")

        figure.tight_layout()
        figure.savefig(output_path, dpi=150)
        plt.close(figure)

    def plot_anomaly_alerts(
        self,
        weekly_counts: pd.DataFrame,
        scored_data: pd.DataFrame,
        output_path: Path,
    ) -> None:
        # La línea base usa todos los reportes (weekly_counts), igual que
        # plot_weekly_frequency; scored_data solo aporta las marcas de
        # alerta, porque sus totales excluyen series sin historial.
        weekly_totals = (
            weekly_counts
            .groupby("Semana")["Cantidad"]
            .sum()
            .sort_index()
        )
        weekly_totals = self._fill_empty_weeks(weekly_totals)

        # Número de series señaladas por semana para cada método. Un
        # punto binario por semana se saturaría con años de datos (casi
        # toda semana tiene alguna serie alertada); el conteo distingue
        # semanas con muchas series inusuales de las que tienen una sola.
        alerts_per_week = (
            scored_data
            .groupby("Semana")[["Es_alerta", "Es_alerta_referencia"]]
            .sum()
            .reindex(weekly_totals.index, fill_value=0)
        )

        figure, (ax_reports, ax_alerts) = plt.subplots(
            2,
            1,
            figsize=(12, 8),
            sharex=True,
            gridspec_kw={"height_ratios": [2, 1]},
        )

        # Panel superior: contexto de volumen total de reportes.
        ax_reports.plot(weekly_totals.index, weekly_totals.values)
        ax_reports.set_title("Reportes por semana y series señaladas")
        ax_reports.set_ylabel("Cantidad de reportes")
        ax_reports.grid(True, alpha=0.3)

        # Panel inferior: cuántas series fueron señaladas cada semana.
        ax_alerts.plot(
            alerts_per_week.index,
            alerts_per_week["Es_alerta"],
            color="red",
            label="Alerta Isolation Forest",
        )
        ax_alerts.plot(
            alerts_per_week.index,
            alerts_per_week["Es_alerta_referencia"],
            color="blue",
            alpha=0.7,
            label="Alerta regla de referencia",
        )

        ax_alerts.xaxis.set_major_formatter(
            mdates.DateFormatter("%d/%m/%Y")
        )
        figure.autofmt_xdate()

        ax_alerts.set_xlabel("Semana")
        ax_alerts.set_ylabel("Series señaladas")
        ax_alerts.legend()
        ax_alerts.grid(True, alpha=0.3)

        figure.tight_layout()
        figure.savefig(output_path, dpi=150)
        plt.close(figure)