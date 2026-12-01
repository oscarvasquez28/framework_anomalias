"""Punto de entrada del framework de análisis de anomalías.

Pipeline: carga -> anonimización -> validación -> agregación
semanal/mensual -> gráficas exploratorias.
"""

from config import DATA_DIR, OUTPUT_DIR
from data_loader import DataLoader
from anonymization import DataAnonymizer
from validation import DataValidator
from preprocessing import AnomalyPreprocessor
from visualization import ExploratoryVisualizer


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    loader = DataLoader()
    raw_data = loader.load_folder(DATA_DIR)

    anonymizer = DataAnonymizer()
    reduced_data = anonymizer.anonymize(raw_data)

    validator = DataValidator()
    validated_data, validation_report = validator.validate(reduced_data)

    preprocessor = AnomalyPreprocessor()
    weekly_counts = preprocessor.preprocess(validated_data)

    visualizer = ExploratoryVisualizer()
    visualizer.plot_weekly_frequency(
        weekly_counts,
        OUTPUT_DIR / "frecuencia_semanal.png",
    )
    visualizer.plot_machine_month_heatmap(
        weekly_counts,
        OUTPUT_DIR / "mapa_calor_equipo_mes.png",
    )

    print("Resumen de validación:")
    for item, value in validation_report.items():
        print(f"{item}: {value}")

    print(f"Combinaciones semanales generadas: {len(weekly_counts)}")
    print(f"Gráficas guardadas en: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()