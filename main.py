"""Punto de entrada del framework de análisis de anomalías.

Pipeline: carga -> validación -> anonimización -> preprocesamiento ->
exploración -> detección -> comparación -> interpretación -> reporte.
"""

from config import DATA_DIR, OUTPUT_DIR
from data_loader import DataLoader
from anonymization import DataAnonymizer
from validation import DataValidator
from preprocessing import AnomalyPreprocessor
from visualization import ExploratoryVisualizer
from detector import AnomalyDetector
from evaluation import ModelEvaluator
from interpretation import AnomalyInterpreter
from reporting import ReportGenerator


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Carga y revisión de calidad. La validación corre sobre los datos
    # crudos para que los duplicados sean registros realmente idénticos;
    # después de la anonimización columnas distintas colapsarían y el
    # conteo saldría inflado.
    loader = DataLoader()
    raw_data = loader.load_folder(DATA_DIR)

    validator = DataValidator()
    validated_data, validation_report = validator.validate(raw_data)

    anonymizer = DataAnonymizer()
    reduced_data = anonymizer.anonymize(validated_data)

    # Agrega los reportes por semana, máquina, línea y tipo de anomalía.
    preprocessor = AnomalyPreprocessor()
    weekly_counts = preprocessor.preprocess(reduced_data)

    # Genera las gráficas exploratorias.
    visualizer = ExploratoryVisualizer()
    visualizer.plot_weekly_frequency(
        weekly_counts,
        OUTPUT_DIR / "frecuencia_semanal.png",
    )
    visualizer.plot_machine_month_heatmap(
        weekly_counts,
        OUTPUT_DIR / "mapa_calor_equipo_mes.png",
    )

    # Detecta semanas inusuales y las compara con la regla de referencia.
    detector = AnomalyDetector()
    scored_data, model_summary = detector.detect(weekly_counts)

    evaluator = ModelEvaluator()
    scored_data, evaluation_summary = evaluator.compare(scored_data)

    # Añade una explicación legible para cada alerta del modelo.
    interpreter = AnomalyInterpreter()
    alerts = interpreter.interpret(scored_data)

    # Guarda la gráfica de alertas y los archivos del reporte.
    visualizer.plot_anomaly_alerts(
        weekly_counts,
        scored_data,
        OUTPUT_DIR / "alertas_semanales.png",
    )

    report_generator = ReportGenerator()
    generated_files = report_generator.save(
        OUTPUT_DIR,
        scored_data,
        alerts,
        model_summary,
        evaluation_summary,
    )

    # Muestra un resumen de la ejecución.
    print("Resumen de validación:")
    for item, value in validation_report.items():
        print(f"{item}: {value}")

    print(f"Combinaciones semanales generadas: {len(weekly_counts)}")
    print(f"Semanas señaladas para revisión: {model_summary['alertas']}")

    print("Comparación descriptiva:")
    for item, value in evaluation_summary.items():
        print(f"{item}: {value}")

    print(f"Gráficas guardadas en: {OUTPUT_DIR}")
    print("Reportes generados:")
    for path in generated_files.values():
        print(f"- {path}")


if __name__ == "__main__":
    main()