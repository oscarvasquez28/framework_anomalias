"""Carga de archivos CSV de entrada."""

from pathlib import Path

import pandas as pd


class DataLoader:
    """Lee y concatena todos los CSV encontrados en una carpeta."""

    def load_folder(self, folder: Path) -> pd.DataFrame:
        csv_files = sorted(folder.glob("*.csv"))

        if not csv_files:
            raise FileNotFoundError(f"No se encontraron archivos CSV en: {folder}")

        dataframes = []

        for file_path in csv_files:
            # sep=None + engine="python" hace que pandas detecte el
            # delimitador de cada archivo automáticamente.
            try:
                dataframe = pd.read_csv(
                    file_path,
                    sep=None,
                    engine="python",
                    encoding="utf-8-sig",
                )
            except UnicodeDecodeError:
                # Los archivos exportados desde Windows vienen en cp1252;
                # "replace" evita que bytes sueltos inválidos rompan la lectura.
                dataframe = pd.read_csv(
                    file_path,
                    sep=None,
                    engine="python",
                    encoding="cp1252",
                    encoding_errors="replace",
                )

            dataframes.append(dataframe)

        # Un solo DataFrame con todos los archivos, índice reiniciado.
        combined_data = pd.concat(dataframes, ignore_index=True)
        return combined_data