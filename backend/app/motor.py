"""Motor de sugerencias: copia fiel de la celda 96 del notebook.

Diferencias, todas sin efecto en los resultados:
- Las tablas y los modelos se reciben al crear el Motor en lugar de leerse de variables globales.
- sugerir devuelve las 3 mejores opciones (head(3)) con todas sus columnas, sin redondear; el redondeo se hace
  en la API.
- Si ninguna móvil pasa los filtros, devuelve (None, None, vacía) en lugar de fallar.
"""

import numpy as np
import pandas as pd

from .datos import Datos
from .modelos import Modelos
from .reglas import COMPAT, ESTADOS_LIBRES, OBJETIVO, PENALIDAD, VENTANA_COSTO
from .variables import agregar_variables


class Motor:
    def __init__(self, datos: Datos, modelos: Modelos):
        self.datos = datos
        self.modelos = modelos

    def preparar(self, filas: list[dict], momento) -> pd.DataFrame:
        df = pd.DataFrame(filas)
        df["fecha_hora_asignacion"] = pd.Timestamp(momento)
        return agregar_variables(df, self.datos.matriz, self.datos.trafico, self.datos.moviles)

    def predecir_llegada(self, filas: list[dict], momento, pesimista: bool = False):
        # filas: lista de dicts con zona_origen_movil, id_zona, id_movil, tipo_movil, rol, clasificacion_al_asignar
        df = self.preparar(filas, momento)
        if pesimista:
            pred = self.modelos.predecir_p90_sin_ajuste(df) + self.modelos.ajuste_p90
        else:
            pred = self.modelos.predecir_red(df)
        return np.maximum(pred, 1), df["distancia_km_matriz"].to_numpy()

    def zonas_descubiertas(self, flota_libre: pd.DataFrame, momento, excluir=None) -> int:
        alta = self.datos.alta
        amb = flota_libre[flota_libre["tipo_movil"].isin(["TAM", "TAB"]) & (flota_libre["id_movil"] != excluir)]
        if amb.empty:
            return len(alta)
        filas = [dict(zona_origen_movil=a.zona, id_zona=z, id_movil=a.id_movil, tipo_movil=a.tipo_movil,
                      rol="ATENCION_Y_TRASLADO", clasificacion_al_asignar="02") for a in amb.itertuples() for z in alta]
        eta, _ = self.predecir_llegada(filas, momento)
        return int((eta.reshape(len(amb), len(alta)).min(axis=0) > 20).sum())

    def zonas_descubiertas_por_movil(self, flota_libre: pd.DataFrame, momento) -> dict[str, int]:
        """Mismo resultado que llamar zonas_descubiertas(flota_libre, momento, id) - zonas_descubiertas(flota_libre,
        momento) para cada ambulancia libre, pero prediciendo la matriz ambulancias x zonas ALTA una sola vez
        (cada predicción depende solo de su fila). tests/test_notebook.py comprueba la equivalencia."""
        alta = self.datos.alta
        amb = flota_libre[flota_libre["tipo_movil"].isin(["TAM", "TAB"])]
        if amb.empty:
            return {}
        filas = [dict(zona_origen_movil=a.zona, id_zona=z, id_movil=a.id_movil, tipo_movil=a.tipo_movil,
                      rol="ATENCION_Y_TRASLADO", clasificacion_al_asignar="02") for a in amb.itertuples() for z in alta]
        eta, _ = self.predecir_llegada(filas, momento)
        eta = eta.reshape(len(amb), len(alta))
        base = int((eta.min(axis=0) > 20).sum())
        ids = amb["id_movil"].to_numpy()
        salida = {}
        for j, id_movil in enumerate(ids):
            resto = eta[ids != id_movil]
            sin_ella = len(alta) if len(resto) == 0 else int((resto.min(axis=0) > 20).sum())
            salida[id_movil] = sin_ella - base
        return salida

    def sugerir(self, zona_paciente: str, codigo: str, momento, estado_flota: pd.DataFrame, rapido: bool = True):
        # rapido=False usa el bucle literal del notebook para el costo de oportunidad (más lento, mismo resultado)
        # estado_flota: id_movil, tipo_movil, zona, estado, min_para_liberarse
        moviles = self.datos.moviles
        ocupacion = self.datos.ocupacion
        urgente = codigo in ("01", "02")
        f = estado_flota.merge(moviles[["id_movil", "costo_km", "costo_hora"]], on="id_movil")
        f = f[f["estado"] != "FUERA_SERVICIO"]                                                  # R05
        f = f[f["tipo_movil"].map(COMPAT[codigo]) != "NO_PERMITIDA"]
        libre = f["estado"].isin(ESTADOS_LIBRES)
        espera = np.where(libre, 0, f["min_para_liberarse"].fillna(999))
        ok = libre | (urgente & f["tipo_movil"].isin(["TAM", "TAB"]) & (espera <= 60))   # preasignación solo en 01 y 02
        f, espera = f[ok].copy(), espera[ok]
        if f.empty:
            return None, None, f
        f["espera"] = espera
        f["rol"] = np.where(urgente & f["tipo_movil"].isin(["TAM", "TAB"]), "ATENCION_Y_TRASLADO", "ATENCION")
        filas = [dict(zona_origen_movil=r.zona, id_zona=zona_paciente, id_movil=r.id_movil, tipo_movil=r.tipo_movil,
                      rol=r.rol, clasificacion_al_asignar=codigo) for r in f.itertuples()]
        eta, km = self.predecir_llegada(filas, momento)
        p90, _ = self.predecir_llegada(filas, momento, pesimista=True)
        f["eta"] = f["espera"] + eta
        f["eta_pesimista"] = f["espera"] + p90
        f["km"] = km
        f["costo"] = km * f["costo_km"] + (eta + f["tipo_movil"].map(ocupacion)) / 60 * f["costo_hora"]
        compat = f["tipo_movil"].map(COMPAT[codigo])
        f["compatibilidad"] = compat
        f["penalidad"] = compat.map(PENALIDAD).fillna(0)
        objetivo = OBJETIVO[codigo]
        if codigo == "02" and ((f["tipo_movil"] == "TAB") & (f["eta"] <= objetivo)).any():    # D05
            f.loc[f["tipo_movil"] == "TAM", "penalidad"] = 15
        f["zonas_descubiertas"] = 0
        if codigo != "01":                                                                     # D03: costo de oportunidad
            libres = f[f["espera"] == 0]
            if rapido:
                por_movil = self.zonas_descubiertas_por_movil(libres, momento)
                for i, r in f[f["tipo_movil"].isin(["TAM", "TAB"]) & (f["espera"] == 0)].iterrows():
                    f.loc[i, "zonas_descubiertas"] = por_movil[r.id_movil]
            else:
                base = self.zonas_descubiertas(libres, momento)
                for i, r in f[f["tipo_movil"].isin(["TAM", "TAB"]) & (f["espera"] == 0)].iterrows():
                    f.loc[i, "zonas_descubiertas"] = self.zonas_descubiertas(libres, momento, r.id_movil) - base
        f["penalidad"] += np.minimum(12, 4 * f["zonas_descubiertas"])
        f["puntaje"] = f["eta"] + f["penalidad"]
        principales = f[f["tipo_movil"].isin(["TAM", "TAB"])] if urgente else f[f["espera"] == 0]
        principales = principales.sort_values("puntaje")
        if principales.empty:
            return None, None, principales
        mejor = principales.iloc[0]
        ventana = VENTANA_COSTO[codigo] if mejor["eta"] <= objetivo else 3
        cercanas = principales[(principales["puntaje"] <= mejor["puntaje"] + ventana)
                               & (principales["eta"] <= max(objetivo, mejor["eta"]))]
        recomendada = cercanas.sort_values("costo").iloc[0]                                    # D02
        primer_respondiente = None
        vmd = f[(f["tipo_movil"] == "VMD") & (f["espera"] == 0)] if urgente else f.iloc[0:0]
        if not vmd.empty and vmd["eta"].min() <= recomendada["eta"] - 12:                       # R04
            primer_respondiente = vmd.sort_values("eta").iloc[0]
        tabla_opciones = principales.head(3)
        return recomendada, primer_respondiente, tabla_opciones


def cumplimiento(eta: float, eta_pesimista: float, objetivo: float) -> str:
    """'sí' si el tiempo pesimista cumple; 'justo' si solo el esperado cumple; 'no' si el esperado no cumple."""
    if eta_pesimista <= objetivo:
        return "sí"
    if eta <= objetivo:
        return "justo"
    return "no"
