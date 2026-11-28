"""Convierte los modelos exportados por el notebook (celda 104) a formatos que el backend carga sin TensorFlow.

Se corre una sola vez, en un entorno con Keras 3.13.2 y XGBoost 3.4.1 (las versiones del entrenamiento):
    python scripts/convertir_modelos.py --modelos ../../datos/modelos --salida models

Genera:
  red_pesos.npz        pesos de la red (embeddings y capas densas), sin reentrenar
  p90_xgboost.json     modelo de tiempo pesimista en el formato nativo de XGBoost
  preparacion.json     vocab, media, desv, categorías, ajuste_p90 y número de árboles del p90

Nota sobre el p90: en Windows, XGBoost 3.4.1 no logra deserializar el pickle del joblib
("input stream corrupted"), aunque el buffer está completo. Si pasa eso, el script lee el buffer
UBJSON del pickle sin XGBoost y arma el JSON nativo con su sección "Model" (árboles y parámetros).
La equivalencia se comprueba con scripts/verificar_conversion.py.
"""

import argparse
import json
import struct
from pathlib import Path

import joblib
import numpy as np


# ---------------------------------------------------------------- lectura del pickle del p90
def leer_ubjson(d: bytes):
    """Decodificador mínimo de UBJSON (el formato binario en que XGBoost guarda su estado)."""
    pos = 0
    formatos = {"i": ">b", "U": ">B", "I": ">h", "l": ">i", "L": ">q", "d": ">f", "D": ">d"}

    def numero(t):
        nonlocal pos
        fm = formatos[t]
        n = struct.calcsize(fm)
        v = struct.unpack(fm, d[pos:pos + n])[0]
        pos += n
        return v

    def largo():
        nonlocal pos
        t = chr(d[pos]); pos += 1
        return numero(t)

    def valor(t=None):
        nonlocal pos
        if t is None:
            t = chr(d[pos]); pos += 1
        if t in formatos:
            return numero(t)
        if t in "TF":
            return t == "T"
        if t == "Z":
            return None
        if t == "S":
            n = largo(); s = d[pos:pos + n].decode("utf-8"); pos += n
            return s
        if t == "{":
            o = {}
            while chr(d[pos]) != "}":
                n = largo(); k = d[pos:pos + n].decode("utf-8"); pos += n
                o[k] = valor()
            pos += 1
            return o
        if t == "[":
            tipo, cuenta = None, None
            if chr(d[pos]) == "$":
                pos += 1; tipo = chr(d[pos]); pos += 1
            if chr(d[pos]) == "#":
                pos += 1; cuenta = largo()
            if cuenta is not None:
                return [valor(tipo) for _ in range(cuenta)]
            out = []
            while chr(d[pos]) != "]":
                out.append(valor())
            pos += 1
            return out
        raise ValueError(f"UBJSON: tipo desconocido {t!r} en la posición {pos - 1}")

    obj = valor()
    if pos != len(d):
        raise ValueError(f"UBJSON: quedaron {len(d) - pos} bytes sin leer")
    return obj


def cargar_preparacion(ruta: Path):
    """Carga el joblib. Si XGBoost no puede deserializar el p90, devuelve su buffer crudo."""
    import xgboost
    try:
        prep = joblib.load(ruta)
        return prep, None
    except xgboost.core.XGBoostError as e:
        print(f"  Aviso: XGBoost no pudo leer el pickle ({e}). Se lee el buffer directamente.")
    captura = {}
    original = xgboost.core.Booster.__setstate__

    def capturar(self, state):
        captura["raw"] = bytes(state["handle"])
        self.__dict__.update({k: v for k, v in state.items() if k != "handle"})
        self.handle = None

    xgboost.core.Booster.__setstate__ = capturar
    try:
        prep = joblib.load(ruta)
    finally:
        xgboost.core.Booster.__setstate__ = original
    return prep, captura["raw"]


# ---------------------------------------------------------------- programa
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelos", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    args = ap.parse_args()
    args.salida.mkdir(parents=True, exist_ok=True)

    import keras
    import xgboost

    red = keras.saving.load_model(args.modelos / "red_neuronal.keras", compile=False)
    prep, p90_crudo = cargar_preparacion(args.modelos / "ruta_vital_preparacion.joblib")
    cats, nums = prep["categoricas"], prep["numericas"]

    # Red neuronal: pesos de cada capa
    pesos = {}
    for c in cats:
        pesos[f"emb_{c}"] = red.get_layer(f"emb_{c}").get_weights()[0]
    densas = [l for l in red.layers if isinstance(l, keras.layers.Dense)]
    assert [l.name for l in densas] == ["dense", "dense_1", "min_llegada"], [l.name for l in densas]
    assert [l.activation.__name__ for l in densas] == ["relu", "relu", "linear"]
    for i, capa in enumerate(densas):
        w, b = capa.get_weights()
        pesos[f"dense{i}_w"], pesos[f"dense{i}_b"] = w, b
    # Orden de la concatenación: embeddings en el orden de CATEGORICAS y luego las numéricas
    concat = red.get_layer("concatenate")
    orden = [t._keras_history.operation.name for t in concat.input]
    assert orden == [f"emb_{c}" for c in cats] + ["numericas"], orden
    np.savez(args.salida / "red_pesos.npz", **{k: v.astype("float32") for k, v in pesos.items()})

    # Tiempo pesimista: XGBoost en su JSON nativo
    ruta_p90 = args.salida / "p90_xgboost.json"
    if p90_crudo is None:
        prep["modelo_p90"].save_model(ruta_p90)
    else:
        estado = leer_ubjson(p90_crudo)
        modelo = {"learner": estado["Model"]["learner"], "version": estado["Model"]["version"]}
        ruta_p90.write_text(json.dumps(modelo), encoding="utf-8")
    booster = xgboost.Booster()
    booster.load_model(ruta_p90)
    best = booster.attr("best_iteration")
    assert best is not None, "El p90 no tiene best_iteration: no se puede saber cuántos árboles usa predict()"
    n_arboles = int(best) + 1    # XGBRegressor.predict usa los árboles hasta la mejor iteración

    preparacion = {
        "categoricas": cats,
        "numericas": nums,
        "vocab": {c: {str(k): int(v) for k, v in prep["vocab"][c].items()} for c in cats},
        "media": {k: float(v) for k, v in prep["media"].items()},
        "desv": {k: float(v) for k, v in prep["desv"].items()},
        "categorias": {c: [str(v) for v in prep["categorias"][c]] for c in cats},
        "ajuste_p90": float(prep["ajuste_p90"]),
        "p90_n_arboles": n_arboles,
        "versiones_entrenamiento": {"keras": keras.__version__,
                                    "xgboost": ".".join(map(str, json.loads(ruta_p90.read_text())["version"]))},
    }
    (args.salida / "preparacion.json").write_text(json.dumps(preparacion, indent=1), encoding="utf-8")
    for f in sorted(args.salida.iterdir()):
        print(f"  {f.name:22s} {f.stat().st_size / 1024:8.1f} KB")
    print(f"ajuste_p90: {preparacion['ajuste_p90']:+.4f} · árboles p90 usados: {n_arboles} "
          f"de {booster.num_boosted_rounds()}")


if __name__ == "__main__":
    main()
