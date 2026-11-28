"""Carga de los modelos exportados y preparación de sus entradas.

- Red neuronal (modelo principal): mismos pesos que red_neuronal.keras, ejecutada en NumPy.
  Embedding -> Concatenate -> Dense(64, relu) -> Dropout (inactivo al predecir) -> Dense(32, relu) -> Dense(1).
- Tiempo pesimista: XGBoost de cuantil 0,9 más AJUSTE_P90 (celda 87).

a_red y a_categorias son copia fiel de las celdas 79 y 68 del notebook.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb


class Modelos:
    def __init__(self, carpeta: Path):
        prep = json.loads((carpeta / "preparacion.json").read_text(encoding="utf-8"))
        self.categoricas: list[str] = prep["categoricas"]
        self.numericas: list[str] = prep["numericas"]
        self.vocab: dict[str, dict[str, int]] = prep["vocab"]
        self.media = pd.Series(prep["media"])[self.numericas]
        self.desv = pd.Series(prep["desv"])[self.numericas]
        self.categorias: dict[str, list[str]] = prep["categorias"]
        self.ajuste_p90: float = prep["ajuste_p90"]
        self.versiones_entrenamiento: dict = prep.get("versiones_entrenamiento", {})

        with np.load(carpeta / "red_pesos.npz") as w:
            self.embeddings = [w[f"emb_{c}"] for c in self.categoricas]
            self.densas = [(w[f"dense{i}_w"], w[f"dense{i}_b"]) for i in range(3)]

        self.p90 = xgb.Booster()
        self.p90.load_model(carpeta / "p90_xgboost.json")
        self.p90_iteraciones = (0, int(prep["p90_n_arboles"]))

    # ------------------------------------------------------------ red neuronal (celda 79)
    def a_red(self, df: pd.DataFrame) -> dict[str, np.ndarray]:
        entradas = {c: df[c].astype(str).map(self.vocab[c]).fillna(0).astype("int32").to_numpy()
                    for c in self.categoricas}
        entradas["numericas"] = ((df[self.numericas] - self.media) / self.desv).astype("float32").to_numpy()
        return entradas

    def predecir_red(self, df: pd.DataFrame) -> np.ndarray:
        e = self.a_red(df)
        x = np.concatenate([emb[e[c]] for emb, c in zip(self.embeddings, self.categoricas)] + [e["numericas"]],
                           axis=1)
        (w0, b0), (w1, b1), (w2, b2) = self.densas
        h = np.maximum(x @ w0 + b0, 0)
        h = np.maximum(h @ w1 + b1, 0)
        return (h @ w2 + b2).ravel()

    # ------------------------------------------------------------ p90 (celdas 68 y 87)
    def a_categorias(self, X: pd.DataFrame) -> pd.DataFrame:
        X = X.copy()
        for c in self.categoricas:
            X[c] = pd.Categorical(X[c].astype(str), categories=self.categorias[c])
        return X

    def predecir_p90_sin_ajuste(self, df: pd.DataFrame) -> np.ndarray:
        X = self.a_categorias(df[self.categoricas + self.numericas])
        return np.asarray(self.p90.inplace_predict(X, iteration_range=self.p90_iteraciones)).ravel()
