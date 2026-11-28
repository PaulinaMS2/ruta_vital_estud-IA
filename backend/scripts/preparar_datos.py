"""Convierte los archivos del reto (carpeta datos/) en los archivos que el backend usa en tiempo de ejecución.

Se corre una sola vez, en local:
    python scripts/preparar_datos.py --datos ../../datos --salida data

Solo se copian las columnas que usa el motor. Los textos de aviso de los archivos originales no se copian.
Las clasificaciones se guardan como texto ("01", "02", ...), igual que en el notebook (dtype=str).
"""

import argparse
import json
from pathlib import Path

import pandas as pd


def a_registros(df: pd.DataFrame) -> list[dict]:
    # json.dump escribe los float con repr, así que no se pierde precisión
    return [{k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in fila.items()}
            for fila in df.to_dict(orient="records")]


def guardar(obj, ruta: Path) -> None:
    ruta.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {ruta.name:24s} {ruta.stat().st_size / 1024:8.1f} KB")


def ocupacion_mediana(ruta_historico: Path) -> dict:
    # Celdas 7 y 96 del notebook: mediana de min_ocupada por tipo de móvil (se usa en el costo)
    with open(ruta_historico, encoding="utf-8") as f:
        historico = json.load(f)
    p = pd.json_normalize(historico["servicios"], record_path="moviles", meta=["id_servicio"])
    for col in ("fecha_hora_asignacion", "fecha_hora_liberacion"):
        p[col] = pd.to_datetime(p[col])
    p["min_ocupada"] = (p["fecha_hora_liberacion"] - p["fecha_hora_asignacion"]).dt.total_seconds() / 60
    return {k: float(v) for k, v in p.groupby("tipo_movil")["min_ocupada"].median().items()}


def patrones_demanda(ruta_historico: Path) -> dict:
    """Patrones del histórico para generar solicitudes realistas en el turno en vivo:
    solicitudes por hora del día, mezcla de clasificaciones, zonas que más piden y motivos de consulta."""
    with open(ruta_historico, encoding="utf-8") as f:
        historico = json.load(f)
    s = pd.json_normalize(historico["servicios"]).drop(columns=["clasificaciones", "moviles"])
    s["fecha_hora_solicitud"] = pd.to_datetime(s["fecha_hora_solicitud"])
    dias = s["fecha_hora_solicitud"].dt.normalize().nunique()
    por_hora = (s["fecha_hora_solicitud"].dt.hour.value_counts().reindex(range(24), fill_value=0) / dias)
    clas = s["clasificacion_inicial"].astype(str).value_counts(normalize=True)
    zonas = s["id_zona"].value_counts(normalize=True)
    c = pd.json_normalize(historico["servicios"], record_path="clasificaciones", meta=["id_servicio"])
    primera = c[c["secuencia"] == 1]
    motivos = {}
    for codigo, g in primera.groupby("codigo"):
        top = g.groupby(["motivo_consulta", "discriminador"]).size().sort_values(ascending=False).head(10)
        motivos[str(codigo)] = [{"motivo": m, "discriminador": d, "peso": int(n)} for (m, d), n in top.items()]
    return {
        "dias_historico": int(dias),
        "solicitudes_por_hora": [round(float(x), 3) for x in por_hora],
        "clasificacion_inicial": {k: round(float(v), 4) for k, v in clas.items()},
        "zonas": {k: round(float(v), 5) for k, v in zonas.items()},
        "motivos": motivos,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", required=True, type=Path, help="Carpeta con los archivos 01, 02, 05 y 06 del reto")
    ap.add_argument("--salida", required=True, type=Path, help="Carpeta backend/data")
    args = ap.parse_args()
    d, out = args.datos, args.salida
    out.mkdir(parents=True, exist_ok=True)

    # 02: móviles con la zona de su base (celda 7)
    with open(d / "02_moviles_y_bases.json", encoding="utf-8") as f:
        flota = json.load(f)
    bases = pd.DataFrame(flota["bases"])
    moviles = pd.DataFrame(flota["moviles"]).merge(
        bases[["id_base", "id_zona", "nombre_base"]].rename(columns={"id_zona": "zona_base"}), on="id_base")
    moviles = moviles[["id_movil", "tipo_movil", "id_base", "nombre_base", "zona_base", "costo_km", "costo_hora",
                       "activo"]]

    # 05: zonas, matriz y tráfico (celda 5)
    archivo_zonas = d / "05_zonas_y_tiempos.xlsx"
    texto = {"id_zona": str, "zona_origen": str, "zona_destino": str, "tipo_dia": str, "hora_inicio": str}
    zonas = pd.read_excel(archivo_zonas, sheet_name="zonas", dtype=texto)
    zonas = zonas[["id_zona", "municipio", "comuna", "demanda_relativa"]]
    matriz = pd.read_excel(archivo_zonas, sheet_name="matriz_tiempos", dtype=texto)
    trafico = pd.read_excel(archivo_zonas, sheet_name="factor_trafico", dtype=texto)
    trafico["hora"] = trafico["hora_inicio"].astype(str).str[:2].astype(int)
    trafico = trafico[["tipo_dia", "hora", "factor"]]

    # 06: escenarios de referencia (celdas 98 y 101)
    archivo_esc = d / "06_escenarios_referencia.xlsx"
    escenarios = pd.read_excel(archivo_esc, sheet_name="escenarios", dtype=str)
    escenarios["duracion_min"] = escenarios["duracion_min"].astype(int)
    escenarios = escenarios[["id_escenario", "nombre", "descripcion", "fecha_hora_inicio", "tipo_dia", "duracion_min"]]
    estado = pd.read_excel(archivo_esc, sheet_name="estado_inicial_moviles",
                           dtype={"id_escenario": str, "id_movil": str, "tipo_movil": str, "id_base": str,
                                  "estado": str, "id_zona_actual": str, "nota": str})
    estado = estado[["id_escenario", "id_movil", "tipo_movil", "estado", "id_zona_actual", "min_para_liberarse",
                     "nota"]]
    solicitudes = pd.read_excel(archivo_esc, sheet_name="solicitudes",
                                dtype={"clasificacion_inicial": str, "id_zona": str, "id_escenario": str,
                                       "id_solicitud": str})
    solicitudes = solicitudes[["id_escenario", "id_solicitud", "minuto_llegada", "id_zona",
                               "clasificacion_inicial", "motivo_consulta"]]
    decisiones = pd.read_excel(archivo_esc, sheet_name="decision_despachador", dtype=str)
    decisiones["minuto_asignacion"] = decisiones["minuto_asignacion"].astype(int)
    decisiones = decisiones[["id_escenario", "id_solicitud", "minuto_asignacion", "id_movil", "tipo_movil", "rol",
                             "zona_origen_movil", "comentario_coordinador"]]

    print("Archivos generados en", out)
    guardar(a_registros(moviles), out / "moviles.json")
    guardar(a_registros(zonas), out / "zonas.json")
    guardar(a_registros(matriz), out / "matriz.json")
    guardar(a_registros(trafico), out / "trafico.json")
    guardar({"escenarios": a_registros(escenarios),
             "estado_inicial_moviles": a_registros(estado),
             "solicitudes": a_registros(solicitudes),
             "decision_despachador": a_registros(decisiones)}, out / "escenarios.json")
    guardar(ocupacion_mediana(d / "01_servicios_historicos.json"), out / "ocupacion.json")
    guardar(patrones_demanda(d / "01_servicios_historicos.json"), out / "demanda.json")


if __name__ == "__main__":
    main()
