"""Endpoints, validación y mensajes de error en español."""

import pytest

SOLICITUD = {"zona_paciente": "Z-MED-01-02", "clasificacion": "01", "fecha_hora": "2026-03-19T18:00:00",
             "id_escenario": "ESC-02"}


def test_health(cliente):
    r = cliente.get("/health")
    assert r.status_code == 200
    assert r.json()["estado"] == "ok"


def test_catalogos(cliente):
    assert len(cliente.get("/zonas").json()) == 62
    assert len(cliente.get("/moviles").json()) == 26
    clas = cliente.get("/clasificaciones").json()
    assert [(c["codigo"], c["objetivo_min"]) for c in clas] == [("01", 15), ("02", 20), ("07", 45), ("03", 90),
                                                                 ("06", 180)]
    esc = cliente.get("/escenarios").json()
    assert len(esc) == 14
    esc02 = next(e for e in esc if e["id_escenario"] == "ESC-02")
    assert len(esc02["flota"]) == 26
    assert esc02["primera_solicitud"]["clasificacion"] == "02"


def test_sugerir_esc02(cliente):
    r = cliente.post("/sugerir", json=SOLICITUD)
    assert r.status_code == 200, r.text
    b = r.json()
    rec = b["recomendada"]
    assert rec["id_movil"] == "MOV-014" and rec["tipo_movil"] == "TAB" and rec["recomendada"]
    assert rec["tiempo_esperado_min"] == pytest.approx(11.5, abs=0.15)
    assert rec["tiempo_pesimista_min"] == pytest.approx(15.4, abs=0.05)
    assert rec["cumple_objetivo"] == "justo"
    assert b["primer_respondiente"] is None
    assert b["objetivo_min"] == 15 and b["nombre_clasificacion"] == "Emergencia"
    assert [o["id_movil"] for o in b["opciones"]] == ["MOV-013", "MOV-014", "MOV-017"]
    assert sum(o["recomendada"] for o in b["opciones"]) == 1
    puntajes = [o["puntaje"] for o in b["opciones"]]
    assert puntajes == sorted(puntajes)
    assert "decisión es del despachador" in b["aviso"]


def test_sugerir_con_flota_enviada_da_lo_mismo_que_el_escenario(cliente):
    flota = next(e for e in cliente.get("/escenarios").json() if e["id_escenario"] == "ESC-02")["flota"]
    estado = [{"id_movil": m["id_movil"], "estado": m["estado"], "zona": m["zona"],
               "min_para_liberarse": m["min_para_liberarse"]} for m in flota]
    cuerpo = {k: v for k, v in SOLICITUD.items() if k != "id_escenario"} | {"estado_flota": estado}
    a = cliente.post("/sugerir", json=SOLICITUD).json()
    b = cliente.post("/sugerir", json=cuerpo).json()
    assert a["opciones"] == b["opciones"]


def test_primer_respondiente_vmd(cliente):
    # ESC-13 (celda 101): TAB MOV-023 más VMD MOV-008 como primer respondiente (R04)
    esc = next(e for e in cliente.get("/escenarios").json() if e["id_escenario"] == "ESC-13")
    s = esc["primera_solicitud"]
    b = cliente.post("/sugerir", json={"zona_paciente": s["zona_paciente"], "clasificacion": s["clasificacion"],
                                       "fecha_hora": s["fecha_hora"], "id_escenario": "ESC-13"}).json()
    assert b["recomendada"]["id_movil"] == "MOV-023"
    assert b["primer_respondiente"]["id_movil"] == "MOV-008"
    assert b["primer_respondiente"]["tipo_movil"] == "VMD"


def test_sin_opciones(cliente):
    cuerpo = {"zona_paciente": "Z-MED-01-02", "clasificacion": "06", "fecha_hora": "2026-03-19T18:00:00",
              "estado_flota": [{"id_movil": "MOV-001", "estado": "DISPONIBLE", "zona": "Z-MED-10-02"}]}
    r = cliente.post("/sugerir", json=cuerpo)       # una TAM no puede atender un 06
    assert r.status_code == 200
    b = r.json()
    assert b["recomendada"] is None and b["opciones"] == [] and "No hay móviles" in b["mensaje"]


@pytest.mark.parametrize("cambio,texto", [
    ({"zona_paciente": "Z-NO-EXISTE"}, "no existe"),
    ({"clasificacion": "05"}, "Opciones"),
    ({"fecha_hora": "mañana"}, "Fecha y hora no válida"),
    ({"estado_flota": []}, "no ambos"),
    ({"id_escenario": None}, "Envíe un escenario"),
    ({"otro": 1}, "Campo no reconocido"),
])
def test_errores_en_espanol(cliente, cambio, texto):
    r = cliente.post("/sugerir", json=SOLICITUD | cambio)
    assert r.status_code == 422
    assert texto in r.json()["detalle"]


def test_escenario_inexistente(cliente):
    r = cliente.post("/sugerir", json=SOLICITUD | {"id_escenario": "ESC-99"})
    assert r.status_code == 404
    assert "no existe" in r.json()["detalle"]


def test_flota_con_movil_inexistente_o_repetida(cliente):
    base = {k: v for k, v in SOLICITUD.items() if k != "id_escenario"}
    m = {"id_movil": "MOV-014", "estado": "DISPONIBLE", "zona": "Z-MED-04-01"}
    r = cliente.post("/sugerir", json=base | {"estado_flota": [m | {"id_movil": "MOV-999"}]})
    assert r.status_code == 422 and "MOV-999" in r.json()["detalle"]
    r = cliente.post("/sugerir", json=base | {"estado_flota": [m, m]})
    assert r.status_code == 422 and "repetida" in r.json()["detalle"]


def test_predecir_usa_la_base_si_no_hay_origen(cliente):
    r = cliente.post("/predecir", json={"id_movil": "MOV-014", "zona_destino": "Z-MED-01-02", "clasificacion": "02",
                                        "fecha_hora": "2026-03-19T18:00:00"})
    assert r.status_code == 200
    b = r.json()
    assert b["zona_origen"] == "Z-MED-04-01" and b["rol"] == "ATENCION_Y_TRASLADO"
    assert b["tiempo_pesimista_min"] >= b["tiempo_esperado_min"]


def test_cors(cliente):
    r = cliente.options("/sugerir", headers={"Origin": "http://localhost:5173",
                                             "Access-Control-Request-Method": "POST",
                                             "Access-Control-Request-Headers": "content-type"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    r = cliente.options("/sugerir", headers={"Origin": "https://sitio-no-permitido.example",
                                             "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers
