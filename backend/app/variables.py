"""agregar_variables: copia fiel de la celda 28 del notebook.

La única diferencia es que las tablas (matriz, tráfico, móviles) se reciben como argumento
en lugar de leerse de variables globales.
"""

import numpy as np
import pandas as pd

from .reglas import FESTIVOS


def agregar_variables(df: pd.DataFrame, matriz: pd.DataFrame, trafico: pd.DataFrame,
                      moviles: pd.DataFrame) -> pd.DataFrame:
    # Variables que se pueden calcular en el momento de asignar. Sirve para el histórico y para el motor.
    df = df.copy()
    fecha = df["fecha_hora_asignacion"]
    df["tipo_dia"] = "LUNES_A_VIERNES"
    df.loc[fecha.dt.dayofweek == 5, "tipo_dia"] = "SABADO"
    df.loc[(fecha.dt.dayofweek == 6) | fecha.dt.normalize().isin(FESTIVOS), "tipo_dia"] = "DOMINGO_FESTIVO"
    df["hora"] = fecha.dt.hour
    df = df.merge(matriz.rename(columns={"zona_origen": "zona_origen_movil", "zona_destino": "id_zona",
                                         "distancia_km": "distancia_km_matriz"}),
                  on=["zona_origen_movil", "id_zona"], how="left")
    df = df.merge(trafico[["tipo_dia", "hora", "factor"]], on=["tipo_dia", "hora"], how="left")
    df = df.merge(moviles[["id_movil", "zona_base"]], on="id_movil", how="left")
    df["est_matriz_min"] = df["tiempo_valle_min"] * df["factor"]
    hora_decimal = fecha.dt.hour.values + fecha.dt.minute.values / 60
    df["hora_sin"] = np.sin(2 * np.pi * hora_decimal / 24)
    df["hora_cos"] = np.cos(2 * np.pi * hora_decimal / 24)
    df["dia_semana"] = fecha.dt.dayofweek.values
    df["sale_de_base"] = (df["zona_origen_movil"] == df["zona_base"]).astype(int)
    df["misma_zona"] = (df["zona_origen_movil"] == df["id_zona"]).astype(int)
    df["urgente"] = df["clasificacion_al_asignar"].isin(["01", "02"]).astype(int)
    df["est_x_urgente"] = df["est_matriz_min"] * df["urgente"]
    return df
