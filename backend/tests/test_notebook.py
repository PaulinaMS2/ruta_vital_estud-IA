"""El backend debe reproducir los resultados del notebook (celdas 98, 101 y 105).

Tolerancias: los modelos de backend/models vienen de una exportación en la que la red se reentrenó
(MAE en prueba 2,577 frente a 2,578 del notebook), así que el tiempo esperado puede moverse ~0,1 min.
El modelo pesimista (XGBoost) es el mismo, así que su tolerancia es menor.
"""

import pandas as pd
import pytest

from app.evaluacion import comparar_escenarios
from app.motor import cumplimiento
from app.variables import agregar_variables

# Columna "motor" de la celda 101
MOTOR_NOTEBOOK = ["MOV-005", "MOV-014", "MOV-013", "MOV-013 + MOV-015 (VMD)", "MOV-014 + MOV-018 (VMD)", "MOV-004",
                  "MOV-007", "MOV-020", "MOV-016", "MOV-023", "MOV-006", "MOV-016", "MOV-023 + MOV-008 (VMD)",
                  "MOV-004"]


def test_esc02_emergencia_01(mot):
    # Celda 98: ESC-02, emergencia 01 en Z-MED-01-02 el 2026-03-19 a las 18:00
    rec, pr, opciones = mot.sugerir("Z-MED-01-02", "01", "2026-03-19 18:00", mot.datos.flota_escenario("ESC-02"))
    assert rec["id_movil"] == "MOV-014" and rec["tipo_movil"] == "TAB"
    assert rec["eta"] == pytest.approx(11.5, abs=0.15)
    assert rec["eta_pesimista"] == pytest.approx(15.4, abs=0.05)
    assert pr is None
    # La tabla de opciones de la celda 98: las 3 mejores, en el mismo orden
    assert opciones["id_movil"].tolist() == ["MOV-013", "MOV-014", "MOV-017"]
    assert opciones["zonas_descubiertas"].tolist() == [0, 0, 0]
    assert opciones["puntaje"].round(1).tolist() == pytest.approx([11.6, 14.5, 19.6], abs=0.15)


def test_siempre_maximo_3_opciones(mot):
    for e in mot.datos.escenarios.itertuples():
        for codigo in ["01", "02", "07", "03", "06"]:
            _, _, op = mot.sugerir("Z-MED-01-02", codigo, e.fecha_hora_inicio, mot.datos.flota_escenario(e.id_escenario))
            assert len(op) <= 3


def test_14_escenarios_de_referencia(mot):
    # Celda 101
    t = comparar_escenarios(mot)
    assert len(t) == 14
    assert t["motor"].tolist() == MOTOR_NOTEBOOK
    assert round(t["llegada_motor"].mean(), 1) == 17.1
    assert round(t["llegada_despachador"].mean(), 1) == 19.6
    assert int(t["cumple_motor"].sum()) == 12
    assert int(t["cumple_despachador"].sum()) == 10


@pytest.mark.parametrize("codigo", ["01", "02", "07", "03", "06"])
def test_costo_de_oportunidad_rapido_igual_al_del_notebook(mot, codigo):
    # El cálculo agrupado de zonas descubiertas debe dar lo mismo que el bucle literal de la celda 96
    for e in mot.datos.escenarios.itertuples():
        s = mot.datos.solicitudes[mot.datos.solicitudes["id_escenario"] == e.id_escenario].iloc[0]
        momento = pd.Timestamp(e.fecha_hora_inicio) + pd.Timedelta(minutes=int(s.minuto_llegada))
        flota = mot.datos.flota_escenario(e.id_escenario)
        r1, p1, o1 = mot.sugerir(s.id_zona, codigo, momento, flota, rapido=True)
        r2, p2, o2 = mot.sugerir(s.id_zona, codigo, momento, flota, rapido=False)
        pd.testing.assert_frame_equal(o1, o2)
        assert (r1 is None and r2 is None) or r1["id_movil"] == r2["id_movil"]
        assert (p1 is None) == (p2 is None)


def test_prediccion_puntual_celda_105(cliente):
    r = cliente.post("/predecir", json={"id_movil": "MOV-014", "zona_origen": "Z-MED-04-01",
                                        "zona_destino": "Z-MED-01-02", "clasificacion": "01",
                                        "fecha_hora": "2026-03-19T18:12:00", "rol": "ATENCION_Y_TRASLADO"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["tiempo_esperado_min"] == pytest.approx(11.4, abs=0.15)
    assert b["tiempo_pesimista_min"] == pytest.approx(16.0, abs=0.05)
    assert b["km"] == 3.5
    assert b["cumple_objetivo"] == "justo"     # en el notebook: "probablemente"


def test_tipo_dia_y_festivos(mot):
    filas = pd.DataFrame([dict(zona_origen_movil="Z-MED-04-01", id_zona="Z-MED-01-02", id_movil="MOV-014",
                               tipo_movil="TAB", rol="ATENCION", clasificacion_al_asignar="03")] * 4)
    filas["fecha_hora_asignacion"] = pd.to_datetime(["2026-03-19 18:00", "2026-03-21 09:00", "2026-03-22 09:00",
                                                     "2026-04-02 09:00"])
    d = mot.datos
    out = agregar_variables(filas, d.matriz, d.trafico, d.moviles)
    assert out["tipo_dia"].tolist() == ["LUNES_A_VIERNES", "SABADO", "DOMINGO_FESTIVO", "DOMINGO_FESTIVO"]
    assert out[["tiempo_valle_min", "factor", "zona_base"]].notna().all().all()
    assert out["sale_de_base"].tolist() == [1] * 4      # MOV-014 es de la base Norte (Z-MED-04-01)
    assert (out["est_x_urgente"] == 0).all()            # 03 no es urgente


@pytest.mark.parametrize("eta,p90,objetivo,esperado", [
    (11.5, 15.4, 15, "justo"), (10.0, 14.0, 15, "sí"), (15.0, 15.0, 15, "sí"), (16.0, 20.0, 15, "no")])
def test_cumplimiento(eta, p90, objetivo, esperado):
    assert cumplimiento(eta, p90, objetivo) == esperado
