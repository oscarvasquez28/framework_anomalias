# Framework de análisis de anomalías

Pipeline en Python para el análisis exploratorio de reportes de anomalías
en líneas de producción. Detecta semanas con conteos de reportes inusuales
usando **Isolation Forest** y las presenta como candidatas a revisión,
con explicaciones legibles y una comparación descriptiva contra una regla
de referencia basada en el historial.

Las alertas son observaciones inusuales para priorizar una revisión:
**no confirman una falla física ni su causa**.

Para una explicación detallada del funcionamiento interno de cada etapa,
ver [FUNCIONAMIENTO.md](FUNCIONAMIENTO.md).

## Requisitos

- Python 3.9 o superior
- Dependencias:

```bash
python3 -m pip install pandas numpy matplotlib seaborn scikit-learn
```

## Uso

1. Coloca los archivos CSV de reportes en `data/input/`.
2. Ejecuta el pipeline:

```bash
python3 main.py
```

3. Revisa los resultados en la carpeta `output/`.

Los CSV se leen con detección automática de delimitador y soporte para
codificaciones UTF-8 y Windows (cp1252).

## Estructura del proyecto

| Archivo | Responsabilidad |
|---|---|
| `main.py` | Punto de entrada; orquesta el pipeline completo |
| `config.py` | Configuración central: rutas, columnas y parámetros del modelo |
| `data_loader.py` | Carga y concatenación de los CSV; repara filas con comas sin comillas en campos de texto |
| `anonymization.py` | Descarta columnas con datos personales (Empleado, Folio, QR, etc.) |
| `validation.py` | Revisión de calidad: fechas, duplicados y valores faltantes |
| `preprocessing.py` | Agregación en conteos semanales por línea y tipo de anomalía |
| `visualization.py` | Gráficas exploratorias y de alertas en PNG |
| `detector.py` | Detección de semanas inusuales con Isolation Forest |
| `evaluation.py` | Comparación descriptiva contra una regla de referencia (mediana + MAD) y análisis de sensibilidad de la configuración |
| `interpretation.py` | Explicaciones legibles para priorizar la revisión de alertas |
| `reporting.py` | Exportación de resultados y resumen ejecutivo |

## Pipeline

```
carga → validación → anonimización → preprocesamiento →
exploración → detección → comparación → interpretación → reporte
```

1. **Carga**: lee todos los CSV de `data/input/` en un solo DataFrame.
2. **Validación**: reporta fechas inválidas, filas duplicadas y valores
   faltantes. Corre sobre los datos crudos: un duplicado es un registro
   idéntico en todas sus columnas. Los duplicados solo se reportan, no
   se eliminan, porque un re-reporte puede ser legítimo; los valores
   extremos tampoco se tratan aquí porque son el objeto de la detección.
3. **Anonimización**: conserva únicamente las columnas definidas en
   `config.REQUIRED_COLUMNS` y descarta datos personales.
4. **Preprocesamiento**: normaliza las categorías de línea y tipo de
   anomalía (espacios y mayúsculas) para no fragmentar series —por
   ejemplo, "Condicion basica" y "CONDICION BASICA" son la misma
   categoría— y agrega los reportes por semana (lunes ISO), línea y tipo
   de anomalía. La unidad de análisis es la combinación de línea y tipo
   de anomalía: la columna máquina no se incluye porque solo se capturó
   a partir de 2026.
5. **Exploración**: genera gráficas de frecuencia semanal y mapa de calor
   por línea y mes.
6. **Detección**: Isolation Forest puntúa cada semana usando variables de
   su contexto histórico (conteo previo, promedio y desviación de las 4
   semanas anteriores, variación relativa). Las semanas sin historial
   suficiente se excluyen.
7. **Comparación**: se contrasta con una regla robusta de referencia
   (desviación respecto a la mediana en unidades de MAD) y con un segundo
   Isolation Forest que usa solo variables de cambio respecto al historial,
   como análisis de sensibilidad frente al volumen de cada línea. Como no
   hay etiquetas confirmadas, el acuerdo entre métodos es descriptivo;
   no equivale a precisión ni recall.
8. **Interpretación**: cada alerta incluye una explicación legible con la
   diferencia respecto al promedio de las semanas previas.
9. **Reporte**: exporta tablas, resúmenes y gráficas a `output/`.

## Salidas generadas

| Archivo | Contenido |
|---|---|
| `frecuencia_semanal.png` | Total de reportes por semana |
| `mapa_calor_linea_mes.png` | Reportes por línea y mes (top 10 líneas) |
| `alertas_semanales.png` | Semanas señaladas por el modelo y la regla de referencia |
| `semanas_puntuadas.csv` | Puntuaciones y variables históricas de todas las semanas evaluadas |
| `alertas_para_revision.csv` | Alertas con explicación legible |
| `resumen_modelos.json` | Parámetros y resumen de la comparación |
| `resumen_ejecutivo.md` | Resumen ejecutivo en texto |

## Configuración

Los parámetros se ajustan en `config.py`:

| Parámetro | Descripción | Valor por defecto |
|---|---|---|
| `CONTAMINATION` | Proporción esperada de semanas inusuales para Isolation Forest | `0.005` |
| `MIN_HISTORY_WEEKS` | Semanas mínimas de historial para evaluar una serie | `4` |
| `RANDOM_STATE` | Semilla para reproducibilidad | `42` |

## Notas

- Los archivos de entrada no se incluyen en el repositorio porque
  contienen datos personales; la carpeta `data/` está en `.gitignore`.
- Las salidas en `output/` tampoco se versionan: son artefactos que se
  regeneran en cada corrida.
- Los resultados dependen fuertemente de `CONTAMINATION`: valores más
  altos producen más alertas.
