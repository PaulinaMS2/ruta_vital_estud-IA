"""Casos de prueba al azar para la presentación.

Cada caso toma un escenario del archivo 06 (estado de la flota), una zona, una clasificación y un minuto dentro de
la ventana del escenario, y lo resuelve con el mismo motor de /sugerir. La semilla permite repetir la simulación.
"""

import random

import pandas as pd

from .motor import Motor, cumplimiento
from .reglas import NOMBRE_CLASIFICACION, OBJETIVO, ORDEN


def generar_casos(motor: Motor, cantidad: int, semilla: int, clasificaciones: list[str],
                  escenarios: list[str]) -> list[dict]:
    d = motor.datos
    rng = random.Random(semilla)
    esc = d.escenarios[d.escenarios["id_escenario"].isin(escenarios)].to_dict(orient="records")
    zonas = d.zonas["id_zona"].tolist()
    casos = []
    for i in range(cantidad):
        e = rng.choice(esc)
        minuto = rng.randrange(int(e["duracion_min"]))
        casos.append({"numero": i + 1, "id_escenario": e["id_escenario"], "nombre_escenario": e["nombre"],
                      "zona_paciente": rng.choice(zonas), "clasificacion": rng.choice(clasificaciones),
                      "fecha_hora": pd.Timestamp(e["fecha_hora_inicio"]) + pd.Timedelta(minutes=minuto)})
    return casos


def resolver(motor: Motor, caso: dict):
    flota = motor.datos.flota_escenario(caso["id_escenario"])
    return motor.sugerir(caso["zona_paciente"], caso["clasificacion"], caso["fecha_hora"], flota)


def resumir(casos: list[dict]) -> dict:
    """casos: lista con las claves de CasoSimulado ya calculadas (recomendada como dict o None)."""
    con = [c for c in casos if c["recomendada"] is not None]
    conteo = {"sí": 0, "justo": 0, "no": 0}
    for c in con:
        conteo[c["recomendada"]["cumple_objetivo"]] += 1
    por_tipo = {"TAM": 0, "TAB": 0, "VMD": 0}
    for c in con:
        por_tipo[c["recomendada"]["tipo_movil"]] += 1

    def prom(valores):
        valores = list(valores)
        return round(sum(valores) / len(valores), 1) if valores else None

    por_clas = []
    for cod in ORDEN:
        grupo = [c for c in con if c["clasificacion"] == cod]
        if not grupo:
            continue
        por_clas.append({
            "clasificacion": cod, "nombre": NOMBRE_CLASIFICACION[cod], "objetivo_min": OBJETIVO[cod],
            "casos": len(grupo),
            "cumplen": sum(c["primera_llegada_min"] <= c["objetivo_min"] for c in grupo),
            "primera_llegada_promedio": prom(c["primera_llegada_min"] for c in grupo),
            "tiempo_pesimista_promedio": prom(c["recomendada"]["tiempo_pesimista_min"] for c in grupo),
            "costo_promedio": round(sum(c["recomendada"]["costo"] for c in grupo) / len(grupo)),
        })
    costos = [c["recomendada"]["costo"] for c in con]
    primera_a_tiempo = sum(c["primera_llegada_min"] <= c["objetivo_min"] for c in con)
    return {
        "primera_llegada_a_tiempo": primera_a_tiempo,
        "pct_primera_llegada_a_tiempo": round(100 * primera_a_tiempo / len(con), 1) if con else None,
        "casos": len(casos),
        "con_recomendacion": len(con),
        "sin_recomendacion": len(casos) - len(con),
        "cumplimiento": conteo,
        "pct_cumple": round(100 * (conteo["sí"] + conteo["justo"]) / len(con), 1) if con else None,
        "pct_cumple_pesimista": round(100 * conteo["sí"] / len(con), 1) if con else None,
        "primera_llegada_promedio": prom(c["primera_llegada_min"] for c in con),
        "tiempo_esperado_promedio": prom(c["recomendada"]["tiempo_esperado_min"] for c in con),
        "tiempo_pesimista_promedio": prom(c["recomendada"]["tiempo_pesimista_min"] for c in con),
        "km_promedio": prom(c["recomendada"]["km"] for c in con),
        "costo_total": round(sum(costos)),
        "costo_promedio": round(sum(costos) / len(costos)) if costos else None,
        "con_primer_respondiente": sum(c["primer_respondiente"] is not None for c in con),
        "con_preasignacion": sum(c["recomendada"]["espera_min"] > 0 for c in con),
        "por_tipo": por_tipo,
        "por_clasificacion": por_clas,
    }


__all__ = ["generar_casos", "resolver", "resumir", "cumplimiento"]
