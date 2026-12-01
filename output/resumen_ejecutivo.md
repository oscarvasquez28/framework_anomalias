# Análisis exploratorio de anomalías

- Semanas evaluadas: 31
- Alertas de Isolation Forest: 2
- Alertas de referencia: 4
- Alertas en común: 0
- Alertas con solo variables de cambio: 2 (en común con el modelo principal: 1)

## Interpretación y uso
Las alertas son observaciones inusuales para priorizar una revisión. No confirman una falla física ni su causa. La comparación es descriptiva porque no hay etiquetas históricas confirmadas.

## Archivos generados
- `semanas_puntuadas.csv`: puntuaciones y variables históricas.
- `alertas_para_revision.csv`: alertas con explicación legible.
- `resumen_modelos.json`: parámetros y resumen de comparación.
