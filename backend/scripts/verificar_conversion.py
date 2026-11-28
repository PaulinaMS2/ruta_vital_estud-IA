"""Comprueba que los modelos convertidos dan los mismos resultados que los originales.

Necesita TensorFlow/Keras y los archivos crudos del reto; se corre una vez después de convertir_modelos.py:
    python scripts/verificar_conversion.py --datos ../../datos

Reproduce las celdas 7, 26, 28, 30, 36 y 40 del notebook para armar train/val/test y compara:
  1. red_neuronal.keras (Keras) frente a la red en NumPy, en los 9.822 viajes.
  2. MAE de la red en prueba frente a comparacion_modelos.csv.
  3. p90 convertido: ajuste de calibración y cobertura frente a la celda 87.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from app.modelos import Modelos  # noqa: E402
from app.reglas import CATEGORICAS, NUMERICAS  # noqa: E402
from app.variables import agregar_variables  # noqa: E402


def minutos(fin, inicio):
    return (fin - inicio).dt.total_seconds() / 60


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", required=True, type=Path)
    args = ap.parse_args()
    d = args.datos

    # Celda 5 y 7
    with open(d / "01_servicios_historicos.json", encoding="utf-8") as f:
        historico = json.load(f)
    with open(d / "02_moviles_y_bases.json", encoding="utf-8") as f:
        flota = json.load(f)
    archivo_zonas = d / "05_zonas_y_tiempos.xlsx"
    matriz = pd.read_excel(archivo_zonas, sheet_name="matriz_tiempos")
    trafico = pd.read_excel(archivo_zonas, sheet_name="factor_trafico")
    trafico["hora"] = trafico["hora_inicio"].astype(str).str[:2].astype(int)
    lista = historico["servicios"]
    clasificaciones = pd.json_normalize(lista, record_path="clasificaciones", meta=["id_servicio"])
    participaciones = pd.json_normalize(
        lista, record_path="moviles",
        meta=["id_servicio", "id_zona", "clasificacion_inicial", "clasificacion_final", "fecha_hora_solicitud"])
    bases = pd.DataFrame(flota["bases"])
    moviles = pd.DataFrame(flota["moviles"]).merge(
        bases[["id_base", "id_zona"]].rename(columns={"id_zona": "zona_base"}), on="id_base")
    for df in (clasificaciones, participaciones):
        for col in df.columns:
            if col.startswith("fecha_hora"):
                df[col] = pd.to_datetime(df[col])
    participaciones["min_alistamiento"] = minutos(participaciones["fecha_hora_salida"],
                                                  participaciones["fecha_hora_asignacion"])
    participaciones["min_viaje"] = minutos(participaciones["fecha_hora_llegada"], participaciones["fecha_hora_salida"])
    participaciones["min_llegada"] = minutos(participaciones["fecha_hora_llegada"],
                                             participaciones["fecha_hora_asignacion"])

    # Celda 26
    clasif = (clasificaciones.sort_values("fecha_hora")[["id_servicio", "fecha_hora", "codigo"]]
              .rename(columns={"codigo": "clasificacion_al_asignar"}))
    participaciones = pd.merge_asof(
        participaciones.sort_values("fecha_hora_asignacion"), clasif,
        left_on="fecha_hora_asignacion", right_on="fecha_hora", by="id_servicio",
        direction="backward").drop(columns="fecha_hora")
    participaciones["clasificacion_al_asignar"] = participaciones["clasificacion_al_asignar"].fillna(
        participaciones["clasificacion_inicial"])

    # Celda 28 (con el módulo del backend) y 30
    participaciones = agregar_variables(participaciones, matriz, trafico, moviles)
    participaciones["atipico"] = (participaciones["min_viaje"] - participaciones["est_matriz_min"]) > 45

    # Celda 36 y 40
    obj = "min_llegada"
    tabla = (participaciones[(participaciones["estado"] == "COMPLETADO") & participaciones[obj].notna()
                             & ~participaciones["atipico"]]
             [["id_servicio", "id_movil", "fecha_hora_asignacion"] + CATEGORICAS + NUMERICAS + [obj]]
             .sort_values("fecha_hora_asignacion").reset_index(drop=True))
    t = tabla["fecha_hora_asignacion"]
    train = tabla[t < "2026-04-13"].reset_index(drop=True)
    val = tabla[(t >= "2026-04-13") & (t < "2026-04-22")].reset_index(drop=True)
    test = tabla[t >= "2026-04-22"].reset_index(drop=True)
    print(f"Filas: {len(tabla)} · entrenamiento {len(train)} · validación {len(val)} · prueba {len(test)}")
    assert (len(tabla), len(train), len(val), len(test)) == (9822, 5404, 2346, 2072)

    m = Modelos(RAIZ / "models")
    ok = True

    # 1. Keras frente a NumPy
    import keras
    red = keras.saving.load_model(d / "modelos" / "red_neuronal.keras", compile=False)
    pred_keras = red.predict(m.a_red(tabla), verbose=0, batch_size=4096).ravel()
    pred_numpy = m.predecir_red(tabla)
    dif = np.abs(pred_keras - pred_numpy).max()
    print(f"\n1. Red: diferencia máxima Keras vs NumPy en {len(tabla)} viajes: {dif:.2e} min")
    ok &= dif < 1e-3

    # 2. MAE de la red en prueba frente al CSV exportado
    y_test, y_val = test[obj].to_numpy(), val[obj].to_numpy()
    mae_red = np.abs(m.predecir_red(test) - y_test).mean()
    mae_csv = pd.read_csv(d / "modelos" / "comparacion_modelos.csv", index_col=0).loc["Red neuronal", "MAE (min)"]
    print(f"2. MAE red en prueba: {mae_red:.6f} · comparacion_modelos.csv: {mae_csv:.6f}")
    ok &= abs(mae_red - mae_csv) < 1e-4

    # 3. p90: ajuste recalculado con validación y cobertura en prueba (celda 87)
    p90_val = m.predecir_p90_sin_ajuste(val)
    p90_test = m.predecir_p90_sin_ajuste(test)
    ajuste = np.quantile(y_val - p90_val, 0.9)
    urg = test["urgente"].to_numpy() == 1
    cal = p90_test + m.ajuste_p90
    cob_sin = 100 * (y_test <= p90_test).mean()
    cob = 100 * (y_test <= cal).mean()
    cob_urg = 100 * (y_test[urg] <= cal[urg]).mean()
    print(f"3. p90: ajuste recalculado {ajuste:+.4f} · guardado {m.ajuste_p90:+.4f} (notebook +1.30)")
    print(f"   cobertura sin ajuste {cob_sin:.1f} % (notebook 83.7) · calibrada {cob:.1f} % (90.6) "
          f"· 01 y 02 {cob_urg:.1f} % (94.4)")
    ok &= abs(ajuste - m.ajuste_p90) < 1e-6
    ok &= (round(cob_sin, 1), round(cob, 1), round(cob_urg, 1)) == (83.7, 90.6, 94.4)

    print("\nResultado:", "TODO COINCIDE" if ok else "HAY DIFERENCIAS")
    if ok:
        guardar_metricas(d, m, test, y_test, cal, p90_test, urg, cob_sin, cob, cob_urg, len(train), len(val))
    sys.exit(0 if ok else 1)


def guardar_metricas(d, m, test, y_test, cal, p90_test, urg, cob_sin, cob, cob_urg, n_train, n_val):
    """Escribe models/metricas.json con la precisión del modelo para mostrarla en la app."""
    pred = m.predecir_red(test)
    err = np.abs(pred - y_test)
    clas = test["clasificacion_al_asignar"].to_numpy()
    comp = pd.read_csv(d / "modelos" / "comparacion_modelos.csv", index_col=0)
    diag = pd.read_csv(d / "modelos" / "diagnostico_sobreajuste.csv", index_col=0)
    nombres = {"MAE (min)": "mae", "P90 del error (min)": "p90_error", "R²": "r2", "MAE 01 y 02": "mae_01_02",
               "MAE 07, 03 y 06": "mae_otras"}
    metricas = {
        "conjunto_prueba": {"desde": "2026-04-22", "hasta": "2026-04-30", "viajes": int(len(test)),
                            "entrenamiento": n_train, "validacion": n_val},
        "red": {
            "mae": float(err.mean()),
            "p90_error": float(np.quantile(err, 0.9)),
            "r2": float(1 - ((pred - y_test) ** 2).sum() / ((y_test - y_test.mean()) ** 2).sum()),
            "mae_01_02": float(err[urg].mean()),
            "mae_otras": float(err[~urg].mean()),
            "sesgo": float((pred - y_test).mean()),
            "pct_error_menor_2": float(100 * (err < 2).mean()),
            "pct_error_menor_3": float(100 * (err < 3).mean()),
            "pct_error_menor_5": float(100 * (err < 5).mean()),
            "por_clasificacion": [
                {"clasificacion": c, "viajes": int((clas == c).sum()), "mae": float(err[clas == c].mean()),
                 "llegada_real_promedio": float(y_test[clas == c].mean())}
                for c in ["01", "02", "07", "03", "06"] if (clas == c).any()],
        },
        "pesimista": {
            "ajuste_min": float(m.ajuste_p90),
            "cobertura_sin_ajuste": float(cob_sin),
            "cobertura": float(cob),
            "cobertura_01_02": float(cob_urg),
            "margen_promedio_min": float((cal - pred).mean()),
        },
        "comparacion_modelos": [{"modelo": n, **{nombres[k]: float(v) for k, v in fila.items() if k in nombres}}
                                for n, fila in comp.iterrows()],
        "sobreajuste": [{"modelo": n, "entrenamiento": float(f["Entrenamiento"]), "validacion": float(f["Validación"]),
                         "prueba": float(f["Prueba"])} for n, f in diag.iterrows()],
    }
    (RAIZ / "models" / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=1),
                                                   encoding="utf-8")
    print("Métricas guardadas en models/metricas.json")


if __name__ == "__main__":
    main()
