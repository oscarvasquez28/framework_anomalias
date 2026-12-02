"""Carga de archivos CSV de entrada."""

import re
from pathlib import Path

import pandas as pd

# Fechas tipo dd/mm/aa o dd/mm/aaaa, usado para validar reparaciones.
DATE_LIKE = re.compile(r"^\s*\d{1,2}/\d{1,2}/\d{2,4}\s*$")


class DataLoader:
    """Lee y concatena todos los CSV encontrados en una carpeta."""

    def load_folder(self, folder: Path) -> pd.DataFrame:
        csv_files = sorted(folder.glob("*.csv"))

        if not csv_files:
            raise FileNotFoundError(f"No se encontraron archivos CSV en: {folder}")

        dataframes = []

        for file_path in csv_files:
            dataframes.append(self._read_file(file_path))

        # Un solo DataFrame con todos los archivos, índice reiniciado.
        combined_data = pd.concat(dataframes, ignore_index=True)
        return combined_data

    def _read_file(self, file_path: Path) -> pd.DataFrame:
        # sep=None + engine="python" hace que pandas detecte el
        # delimitador de cada archivo automáticamente.
        try:
            return self._read_with_encoding(file_path, "utf-8-sig", "strict")
        except UnicodeDecodeError:
            # Los archivos exportados desde Windows vienen en cp1252;
            # "replace" evita que bytes sueltos inválidos rompan la lectura.
            return self._read_with_encoding(file_path, "cp1252", "replace")

    def _read_with_encoding(
        self,
        file_path: Path,
        encoding: str,
        encoding_errors: str,
    ) -> pd.DataFrame:
        # Lee solo el encabezado para localizar las columnas de fecha;
        # sirven de ancla para validar filas reparadas.
        header = pd.read_csv(
            file_path,
            sep=None,
            engine="python",
            encoding=encoding,
            encoding_errors=encoding_errors,
            nrows=0,
        )
        date_positions = [
            position
            for position, column in enumerate(header.columns)
            if column.startswith("Fecha")
        ]

        bad_line_handler = self._bad_line_handler(
            expected_count=len(header.columns),
            date_positions=date_positions,
        )

        dataframe = pd.read_csv(
            file_path,
            sep=None,
            engine="python",
            encoding=encoding,
            encoding_errors=encoding_errors,
            on_bad_lines=bad_line_handler,
        )

        repaired = bad_line_handler.counts["reparadas"]
        skipped = bad_line_handler.counts["omitidas"]
        if repaired or skipped:
            print(
                f"{file_path.name}: {repaired} filas reparadas, "
                f"{skipped} omitidas por formato inválido"
            )

        return dataframe

    @staticmethod
    def _bad_line_handler(expected_count: int, date_positions: list[int]):
        """Devuelve un manejador de filas malformadas para pandas.

        Las exportaciones a veces traen comas sin comillas dentro de
        campos de texto libre (ej. "Oficinas, escritorios"), lo que
        agrega un campo extra y desalinea el resto de la fila. Si la
        fila tiene exactamente un campo de más, se intenta unir un par
        de campos adyacentes de modo que las columnas de fecha vuelvan
        a caer en su posición; se prefieren uniones donde el fragmento
        derecho empieza con espacio, patrón típico de "texto, texto".
        Filas que no se pueden reparar así se omiten y se contabilizan.
        """
        counts = {"reparadas": 0, "omitidas": 0}

        def valid_dates(fields: list) -> bool:
            # La primera fecha (Fecha Inicio) siempre es fecha real;
            # las demás pueden venir vacías o con '?' en registros aún
            # abiertos, así que solo se exige que no sean texto ajeno.
            first = fields[date_positions[0]] or ""
            if not DATE_LIKE.match(first):
                return False
            for position in date_positions[1:]:
                value = (fields[position] or "").strip()
                if value not in ("", "?") and not DATE_LIKE.match(value):
                    return False
            return True

        def handle(fields: list):
            if len(fields) != expected_count + 1 or not date_positions:
                counts["omitidas"] += 1
                return None

            candidates = []
            for index in range(len(fields) - 1):
                merged = (
                    fields[:index]
                    + [fields[index] + "," + fields[index + 1]]
                    + fields[index + 2:]
                )
                if valid_dates(merged):
                    # Las comas en texto libre suelen ir seguidas de un
                    # espacio ("primero, segundo"); es la mejor pista
                    # para elegir el punto de unión correcto.
                    starts_with_space = fields[index + 1].startswith(" ")
                    candidates.append((starts_with_space, index, merged))

            if not candidates:
                counts["omitidas"] += 1
                return None

            candidates.sort(key=lambda item: (not item[0], item[1]))
            counts["reparadas"] += 1
            return candidates[0][2]

        handle.counts = counts
        return handle
