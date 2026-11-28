"""Tablas que el motor necesita en tiempo de ejecución (generadas por scripts/preparar_datos.py)."""

import json
from pathlib import Path

import pandas as pd


def _leer(ruta: Path):
    return json.loads(ruta.read_text(encoding="utf-8"))


class Datos:
    def __init__(self, carpeta: Path):
        self.moviles = pd.DataFrame(_leer(carpeta / "moviles.json"))
        self.zonas = pd.DataFrame(_leer(carpeta / "zonas.json"))
        self.matriz = pd.DataFrame(_leer(carpeta / "matriz.json"))
        self.trafico = pd.DataFrame(_leer(carpeta / "trafico.json"))
        self.ocupacion: dict[str, float] = _leer(carpeta / "ocupacion.json")
        self.demanda: dict = _leer(carpeta / "demanda.json")

        esc = _leer(carpeta / "escenarios.json")
        self.escenarios = pd.DataFrame(esc["escenarios"])
        # Celda 98: la zona actual de cada móvil se llama "zona" en el motor
        self.estado_inicial = pd.DataFrame(esc["estado_inicial_moviles"]).rename(columns={"id_zona_actual": "zona"})
        self.solicitudes = pd.DataFrame(esc["solicitudes"])
        self.decisiones = pd.DataFrame(esc["decision_despachador"])

        # Celda 96: zonas de demanda ALTA (costo de oportunidad, D03)
        self.alta: list[str] = self.zonas.loc[self.zonas["demanda_relativa"] == "ALTA", "id_zona"].tolist()
        self.ids_zona = set(self.zonas["id_zona"])
        self.ids_movil = set(self.moviles["id_movil"])
        self.ids_escenario = set(self.escenarios["id_escenario"])

    def flota_escenario(self, id_escenario: str) -> pd.DataFrame:
        return self.estado_inicial[self.estado_inicial["id_escenario"] == id_escenario]
