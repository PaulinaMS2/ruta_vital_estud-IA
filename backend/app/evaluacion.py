"""Comparación del motor con el despachador en los 14 escenarios de referencia (celda 101 del notebook)."""

import pandas as pd

from .motor import Motor
from .reglas import OBJETIVO


def comparar_escenarios(motor: Motor) -> pd.DataFrame:
    datos = motor.datos
    filas = []
    for e in datos.escenarios.itertuples():
        sol = datos.solicitudes
        s = sol[sol["id_escenario"] == e.id_escenario].sort_values("minuto_llegada").iloc[0]
        dec = datos.decisiones
        d = dec[(dec["id_escenario"] == e.id_escenario) & (dec["id_solicitud"] == s.id_solicitud)]
        d = d.sort_values("minuto_asignacion").iloc[0]
        momento = pd.Timestamp(e.fecha_hora_inicio) + pd.Timedelta(minutes=int(s.minuto_llegada))
        flota_e = datos.flota_escenario(e.id_escenario)
        rec, pr, _ = motor.sugerir(s.id_zona, s.clasificacion_inicial, momento, flota_e)
        rol_d = "ATENCION" if d.rol == "APOYO_MEDICO" else d.rol
        eta_d, _ = motor.predecir_llegada(
            [dict(zona_origen_movil=d.zona_origen_movil, id_zona=s.id_zona, id_movil=d.id_movil,
                  tipo_movil=d.tipo_movil, rol=rol_d, clasificacion_al_asignar=s.clasificacion_inicial)],
            momento + pd.Timedelta(minutes=int(d.minuto_asignacion - s.minuto_llegada)))
        llegada_d = (d.minuto_asignacion - s.minuto_llegada) + eta_d[0]
        llegada_m = min(rec["eta"], pr["eta"]) if pr is not None else rec["eta"]
        filas.append({"escenario": e.id_escenario, "nombre": e.nombre, "clasificacion": s.clasificacion_inicial,
                      "motor": rec["id_movil"] + (f" + {pr['id_movil']} (VMD)" if pr is not None else ""),
                      "despachador": d.id_movil, "llegada_motor": round(llegada_m, 1),
                      "llegada_despachador": round(llegada_d, 1), "objetivo": OBJETIVO[s.clasificacion_inicial],
                      "comentario_coordinador": d.comentario_coordinador})
    tabla = pd.DataFrame(filas)
    tabla["cumple_motor"] = tabla["llegada_motor"] <= tabla["objetivo"]
    tabla["cumple_despachador"] = tabla["llegada_despachador"] <= tabla["objetivo"]
    return tabla
