# Funcionamiento del proyecto

Documentación detallada del pipeline de detección de anomalías: qué hace
cada etapa, por qué se tomaron las decisiones de diseño y qué resultados
produce. Para una guía rápida de uso, ver `README.md`.

## Datos de entrada

Los archivos de entrada son exportaciones CSV del sistema de reportes de
la planta: un registro por anomalía reportada, con columnas como fecha de
inicio, línea, máquina, área, tipo de anomalía, empleado y folio. En el
análisis de referencia se usaron seis archivos anuales (2021–2026) con
94,274 registros.

Los datos **no se incluyen en el repositorio** porque contienen datos
personales; la carpeta `data/` está en `.gitignore`.

## Etapa 1: Carga (`data_loader.py`)

Lee todos los CSV de `data/input/` y los concatena en un solo DataFrame.
Resuelve tres problemas típicos de exportaciones reales:

- **Delimitador desconocido**: pandas lo detecta automáticamente por
  archivo (`sep=None` con el motor de Python).
- **Codificación**: intenta UTF-8 primero; si falla, usa cp1252 (la
  codificación habitual de exportaciones hechas en Windows), tolerando
  bytes inválidos sueltos.
- **Filas malformadas**: algunas filas traen comas sin comillas dentro de
  campos de texto (por ejemplo en la descripción de la anomalía), lo que
  descuadra las columnas. El cargador las repara uniendo los fragmentos
  sobrantes y **validando que las columnas de fecha queden alineadas**
  con formato de fecha; si la reparación no cuadra, omite la fila y lo
  reporta. En la corrida de referencia: 5 filas reparadas, 0 omitidas.

## Etapa 2: Validación (`validation.py`)

Revisa la calidad de los datos **crudos** (antes de anonimizar, para que
los duplicados sean reales y no artefactos de columnas descartadas) y
reporta:

- **Fechas inválidas**: registros cuya fecha de inicio no se puede
  interpretar (0 en la corrida de referencia).
- **Filas duplicadas exactas**: registros idénticos en todas sus columnas
  (26 en la corrida de referencia). Solo se reportan, **no se eliminan**:
  un re-reporte de la misma anomalía puede ser un evento legítimo.
- **Valores faltantes por columna**: en la corrida de referencia, 7,380
  registros sin tipo de anomalía (7.8%) y ~88% sin máquina/área, porque
  esos campos solo se capturan desde 2026.

Los valores extremos **no se tratan** en esta etapa: son precisamente el
objeto de la detección.

## Etapa 3: Anonimización (`anonymization.py`)

Conserva únicamente las columnas necesarias para el análisis
(`config.REQUIRED_COLUMNS`: fecha, área, línea, máquina y tipo de
anomalía) y descarta las que contienen datos personales (empleado,
folio, código QR, descripciones de texto libre). Ninguna etapa posterior
tiene acceso a información identificable.

## Etapa 4: Preprocesamiento (`preprocessing.py`)

Convierte los registros individuales en **series de tiempo semanales**:

1. **Normalización de categorías**: limpia espacios sobrantes y unifica
   mayúsculas en línea y tipo de anomalía. Sin este paso, variantes de
   escritura como "Condicion basica" y "CONDICION BASICA" formarían
   series separadas con historiales fragmentados; en los datos reales
   esto unificó 22 categorías crudas en 14 reales. Las cadenas vacías se
   tratan como dato faltante.
2. **Tratamiento de faltantes**: los registros sin tipo de anomalía se
   conservan bajo la categoría explícita `"Sin dato"` en lugar de
   descartarse, porque siguen siendo reportes operativos reales.
3. **Agregación semanal**: cada reporte se asigna al lunes de su semana
   ISO y se cuenta cuántos reportes hubo por semana, línea y tipo de
   anomalía.

**Unidad de análisis**: la combinación de *línea + tipo de anomalía*.
La columna máquina no se incluye porque solo se captura a partir de 2026
(88% de faltantes en el histórico); la línea existe en todos los años y
produce series comparables en el tiempo. En la corrida de referencia:
704 series.

## Etapa 5: Exploración (`visualization.py`)

Genera las gráficas exploratorias:

- **Frecuencia semanal** (`frecuencia_semanal.png`): total de reportes
  por semana en toda la planta. Las semanas sin ningún reporte se
  rellenan con cero en el eje en lugar de conectar el hueco, para no
  ocultar paros ni periodos sin actividad.
- **Mapa de calor** (`mapa_calor_linea_mes.png`): intensidad de reportes
  por línea (top 10) y mes, que revela cambios estructurales: líneas que
  aparecen, desaparecen o cambian de volumen a lo largo de los años.

## Etapa 6: Detección (`detector.py`)

El núcleo del proyecto. Funciona así:

**a) Panel completo por serie.** Cada serie (línea × tipo) se expande a
un panel semanal continuo: las semanas sin reportes entre el primer y el
último registro de la serie se rellenan con conteo cero. Esto es
importante porque una semana con cero reportes en una línea normalmente
activa **es en sí misma una señal** (posible sub-reporte o paro), no un
dato ausente.

**b) Variables históricas sin fuga temporal.** Para cada semana se
calculan variables construidas **exclusivamente con semanas anteriores**
(desplazadas con `shift(1)`), de modo que el conteo actual nunca forma
parte de su propia referencia:

| Variable | Descripción |
|---|---|
| `Conteo_previo` | Reportes de la semana anterior |
| `Promedio_previo_4s` | Media de las 4 semanas previas |
| `Desv_previa_4s` | Desviación estándar de las 4 semanas previas |
| `Cambio_vs_promedio` | Conteo actual menos el promedio previo |
| `Variacion_relativa` | Cambio relativo al promedio previo (normalizado) |
| `Log_conteo` | log(1 + conteo), para comprimir la escala |

La ventana de 4 semanas es deliberadamente corta porque el volumen de
reportes **no es estacionario**: lo normal en 2022 no es lo normal en
2025, así que la referencia debe ser el comportamiento reciente de cada
serie, no un promedio global.

También se calculan la **mediana y el MAD** del historial (insumos de la
regla de referencia de la etapa 7) sobre el panel completo, antes de
filtrar: si se calcularan después, las primeras semanas evaluadas no
tendrían contexto.

**c) Filtro de historial mínimo.** Solo se evalúan semanas con al menos
`MIN_HISTORY_WEEKS` (4) semanas previas de contexto; las demás se
excluyen porque no hay referencia para juzgarlas. En la corrida de
referencia: 48,696 observaciones evaluadas.

**d) Isolation Forest.** Se ajusta un `IsolationForest` de scikit-learn
(200 árboles, `random_state` fijo para reproducibilidad) sobre las 6
variables. El algoritmo construye árboles de aislamiento aleatorios: las
observaciones inusuales se aíslan en pocas particiones, y esa facilidad
de aislamiento se convierte en una puntuación de anomalía. Es un método
**no supervisado**: no necesita ejemplos etiquetados de anomalías, que
no existen en este dominio.

**e) Umbral por cuota.** El parámetro `contamination` (0.005) fija la
proporción de observaciones marcadas: el modelo siempre señala el 0.5%
más inusual de las observaciones evaluadas. Es una cuota relativa a la
muestra, no un umbral absoluto — se eligió para producir un volumen de
alertas revisable por humanos (~0.8 series por semana en la práctica).
Las alertas se ordenan por puntuación, de modo que aunque la cuota sea
fija, la revisión puede priorizarse.

Resultado de la corrida de referencia: 244 alertas (118 por aumento
inusual de reportes, 126 por caída inusual, 12 de ellas caídas hasta
cero reportes).

## Etapa 7: Comparación descriptiva (`evaluation.py`)

Como **no existen etiquetas históricas** que confirmen cuáles semanas
fueron anomalías reales, no es posible calcular precisión, recall ni F1.
La evaluación es descriptiva y usa dos contrastes:

**a) Regla de referencia robusta.** Una regla clásica e interpretable:
alertar cuando el conteo se desvía de la mediana de las 4 semanas
previas en más de `3 × 1.4826 × MAD` (el factor 1.4826 hace al MAD
comparable con la desviación estándar bajo normalidad), con un mínimo de
1 reporte para no marcar cambios diminutos cuando MAD = 0. En la corrida
de referencia esta regla generó 4,653 alertas (~16 por semana), un
volumen irrevisable en la práctica, frente a las 244 del modelo — un
hallazgo sobre la utilidad operativa del enfoque multivariado.

**b) Análisis de sensibilidad.** Un segundo Isolation Forest idéntico
pero usando solo las dos variables de cambio relativo (sin nivel
absoluto), para comprobar si las alertas del modelo principal dependen
del volumen de cada línea o del cambio respecto a su propio historial.

**c) Índice de Jaccard.** El acuerdo entre métodos se mide como
intersección sobre unión de las alertas. Se eligió porque normaliza por
el tamaño de ambos conjuntos: a diferencia del conteo de coincidencias,
no se infla cuando un método marca mucho más que el otro. Si ambos
conjuntos están vacíos el índice es indefinido y se reporta como `null`
en lugar de simular un acuerdo perfecto. Resultados de referencia:
jaccard 0.017 contra la regla (muy distintos en lo que priorizan) y
0.119 contra el modelo solo-cambio.

El acuerdo entre métodos es evidencia a favor de una observación, pero
**no prueba que sea una anomalía real**: dos métodos pueden coincidir y
ambos equivocarse.

## Etapa 8: Interpretación (`interpretation.py`)

Cada alerta se acompaña de una explicación en lenguaje natural. Ejemplo
real de la corrida de referencia:

> Línea ELABORACION DE SALSAS, CONDICION BASICA: 115 reportes, 55.75
> por encima del promedio de las cuatro semanas previas (59.25). La
> regla de referencia no la señala. Revisar con el área responsable.

La explicación indica dirección (aumento o caída), magnitud del cambio
y si la regla de referencia coincide — sin atribuir causas, porque el
modelo no las conoce. Las caídas son tan relevantes como los aumentos:
una caída en reportes puede indicar sub-reporte (menos personal
registrando o menos recorridos), no necesariamente menos fallas.

## Etapa 9: Reporte (`reporting.py`)

Exporta todo a `output/`:

| Archivo | Contenido |
|---|---|
| `frecuencia_semanal.png` | Total de reportes por semana |
| `mapa_calor_linea_mes.png` | Reportes por línea y mes (top 10 líneas) |
| `alertas_semanales.png` | Panel doble: volumen semanal y número de series señaladas por semana por cada método |
| `semanas_puntuadas.csv` | Puntuaciones, variables históricas y marcas de los tres métodos para todas las semanas evaluadas |
| `alertas_para_revision.csv` | Solo las alertas, ordenadas por puntuación, con explicación legible |
| `resumen_modelos.json` | Parámetros del modelo y métricas de la comparación |
| `resumen_ejecutivo.md` | Resumen ejecutivo en texto |

La gráfica de alertas usa **conteo de series por semana** en lugar de una
marca binaria: con años de datos casi toda semana tiene alguna serie
alertada, y el conteo distingue una semana con varias series inusuales
(posible evento sistémico) de una con una sola.

Las salidas no se versionan (`output/` está en `.gitignore`): son
artefactos que se regeneran en cada corrida.

## Limitaciones conocidas

- **Sin validación supervisada**: al no haber etiquetas de anomalías
  reales, la comparación entre métodos es descriptiva; no mide exactitud.
- **Cuota fija de alertas**: `contamination` hace que el modelo marque
  siempre la misma proporción de observaciones, haya o no haya anomalías
  reales; el umbral es relativo a la muestra, no absoluto.
- **Modelo transductivo**: se ajusta y aplica sobre el mismo histórico;
  el objetivo es detección retroactiva, no predicción a futuro.
- **Las causas requieren revisión humana**: el sistema prioriza, no
  diagnostica.
