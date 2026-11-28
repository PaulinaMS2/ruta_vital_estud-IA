"""Endpoints para la presentación: /simular, /evaluacion y /metricas."""

import pytest


def test_simular_es_repetible_con_la_misma_semilla(cliente):
    a = cliente.post("/simular", json={"cantidad": 8, "semilla": 2026})
    b = cliente.post("/simular", json={"cantidad": 8, "semilla": 2026})
    assert a.status_code == 200, a.text
    assert a.json() == b.json()
    c = cliente.post("/simular", json={"cantidad": 8, "semilla": 7}).json()
    assert [x["zona_paciente"] for x in c["casos"]] != [x["zona_paciente"] for x in a.json()["casos"]]


def test_simular_resumen_cuadra_con_los_casos(cliente):
    b = cliente.post("/simular", json={"cantidad": 15, "semilla": 11}).json()
    casos, r = b["casos"], b["resumen"]
    assert len(casos) == r["casos"] == 15
    con = [c for c in casos if c["recomendada"]]
    assert r["con_recomendacion"] == len(con)
    assert sum(r["cumplimiento"].values()) == len(con)
    assert sum(r["por_tipo"].values()) == len(con)
    assert r["costo_total"] == pytest.approx(sum(c["recomendada"]["costo"] for c in con), abs=1)
    assert r["primera_llegada_a_tiempo"] == sum(c["primera_llegada_min"] <= c["objetivo_min"] for c in con)
    for c in casos:
        assert len(c["opciones"]) <= 3
        if c["recomendada"]:
            assert c["primera_llegada_min"] <= c["recomendada"]["tiempo_esperado_min"]


def test_simular_respeta_los_filtros(cliente):
    b = cliente.post("/simular", json={"cantidad": 6, "semilla": 3, "clasificaciones": ["01"],
                                       "escenarios": ["ESC-02"]}).json()
    assert {c["clasificacion"] for c in b["casos"]} == {"01"}
    assert {c["id_escenario"] for c in b["casos"]} == {"ESC-02"}


def test_simular_sin_semilla_devuelve_la_usada(cliente):
    b = cliente.post("/simular", json={"cantidad": 2}).json()
    again = cliente.post("/simular", json={"cantidad": 2, "semilla": b["semilla"]}).json()
    assert again["casos"] == b["casos"]


@pytest.mark.parametrize("cuerpo,texto", [
    ({"cantidad": 31}, "menor o igual a 30"),
    ({"cantidad": 0}, "mayor o igual a 1"),
    ({"clasificaciones": []}, "no puede estar vacía"),
    ({"escenarios": ["ESC-99"]}, "no existe"),
])
def test_simular_errores(cliente, cuerpo, texto):
    r = cliente.post("/simular", json=cuerpo)
    assert r.status_code == 422 and texto in r.json()["detalle"]


def test_evaluacion_reproduce_la_celda_101(cliente):
    b = cliente.get("/evaluacion").json()
    assert len(b["filas"]) == 14
    assert b["llegada_promedio_motor"] == 17.1 and b["llegada_promedio_despachador"] == 19.6
    assert b["cumplen_motor"] == 12 and b["cumplen_despachador"] == 10


def test_parametros_del_turno(cliente):
    b = cliente.get("/turno/parametros").json()
    assert len(b["solicitudes_por_hora"]) == 24
    assert sum(b["solicitudes_por_hora"]) == pytest.approx(226, abs=1)        # 226 solicitudes por día (celda 16)
    assert set(b["clasificacion_inicial"]) == {"01", "02", "07", "03", "06"}
    assert sum(b["clasificacion_inicial"].values()) == pytest.approx(1, abs=0.001)
    assert len(b["zonas"]) == 62
    assert set(b["ocupacion_min"]) == {"TAM", "TAB", "VMD"}
    assert all(len(v) > 0 for v in b["motivos"].values())


def test_metricas(cliente):
    b = cliente.get("/metricas").json()
    assert b["red"]["mae"] == pytest.approx(2.577, abs=0.001)
    assert b["pesimista"]["cobertura"] == pytest.approx(90.6, abs=0.05)
    assert {f["modelo"] for f in b["comparacion_modelos"]} >= {"Red neuronal", "Regresión lineal"}
