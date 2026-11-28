"""API de Ruta Vital: sugiere qué móvil enviar a cada solicitud prehospitalaria."""

import json
import random
from contextlib import asynccontextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config
from .datos import Datos
from .evaluacion import comparar_escenarios
from .modelos import Modelos
from .motor import Motor, cumplimiento
from .reglas import COMPAT, NOMBRE_CLASIFICACION, OBJETIVO, ORDEN
from .schemas import (CasoSimulado, ClasificacionInfo, Error, Escenario, Metricas, Movil, Opcion, ParametrosTurno,
                      RespuestaEvaluacion, RespuestaPredecir, RespuestaSimular, RespuestaSugerir, Salud,
                      SolicitudPredecir, SolicitudSimular, SolicitudSugerir, Zona)
from .simulacion import generar_casos, resolver, resumir

ZONA_HORARIA = ZoneInfo("America/Bogota")
estado: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    datos = Datos(config.CARPETA_DATOS)
    estado["motor"] = Motor(datos, Modelos(config.CARPETA_MODELOS))
    estado["metricas"] = json.loads((config.CARPETA_MODELOS / "metricas.json").read_text(encoding="utf-8"))
    yield
    estado.clear()


app = FastAPI(
    title="Ruta Vital API",
    version=config.VERSION,
    description="Sugiere qué móvil (TAM, TAB o VMD) enviar a cada solicitud. " + config.AVISO,
    lifespan=lifespan,
    responses={422: {"model": Error}},
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.origenes_permitidos(),
    allow_origin_regex=config.regex_origenes(),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


def motor() -> Motor:
    return estado["motor"]


# ------------------------------------------------------------------ errores en español
MENSAJES = {
    "missing": "Falta este campo obligatorio.",
    "extra_forbidden": "Campo no reconocido.",
    "string_type": "Debe ser texto.",
    "float_parsing": "Debe ser un número.",
    "float_type": "Debe ser un número.",
    "list_type": "Debe ser una lista.",
    "model_attributes_type": "Debe ser un objeto JSON.",
    "dict_type": "Debe ser un objeto JSON.",
    "json_invalid": "El cuerpo de la petición no es un JSON válido.",
    "datetime_parsing": "Fecha y hora no válida. Use el formato AAAA-MM-DDTHH:MM, por ejemplo 2026-03-19T18:00.",
    "datetime_from_date_parsing": "Fecha y hora no válida. Use el formato AAAA-MM-DDTHH:MM, "
                                  "por ejemplo 2026-03-19T18:00.",
    "datetime_type": "Fecha y hora no válida. Use el formato AAAA-MM-DDTHH:MM, por ejemplo 2026-03-19T18:00.",
}


def traducir(err: dict) -> dict:
    campo = ".".join(str(p) for p in err.get("loc", ()) if p != "body") or "petición"
    tipo = err.get("type", "")
    ctx = err.get("ctx") or {}
    if tipo == "literal_error":
        mensaje = f"Valor no válido. Opciones: {ctx.get('expected', '')}.".replace(" or ", " o ")
    elif tipo == "greater_than_equal":
        mensaje = f"Debe ser mayor o igual a {ctx.get('ge')}."
    elif tipo == "less_than_equal":
        mensaje = f"Debe ser menor o igual a {ctx.get('le')}."
    elif tipo == "too_short":
        mensaje = "La lista no puede estar vacía."
    elif tipo in ("int_parsing", "int_type", "int_from_float"):
        mensaje = "Debe ser un número entero."
    elif tipo == "value_error":
        mensaje = str(ctx.get("error", err.get("msg", "")))
    else:
        mensaje = MENSAJES.get(tipo, "Valor no válido.")
    return {"campo": campo, "mensaje": mensaje}


@app.exception_handler(RequestValidationError)
async def error_validacion(request: Request, exc: RequestValidationError):
    errores = [traducir(e) for e in exc.errors()]
    detalle = "Revise los datos enviados. " + " ".join(f"{e['campo']}: {e['mensaje']}" for e in errores)
    return JSONResponse(status_code=422, content={"detalle": detalle, "errores": errores})


@app.exception_handler(HTTPException)
async def error_http(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detalle": exc.detail})


@app.exception_handler(Exception)
async def error_inesperado(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detalle": "Error interno al calcular la sugerencia. "
                                                              "Intente de nuevo o revise los datos enviados."})


def error_datos(mensaje: str, campo: str) -> HTTPException:
    return HTTPException(status_code=422, detail=f"{campo}: {mensaje}")


def hora_local(fecha: datetime) -> pd.Timestamp:
    # El modelo se entrenó con horas locales sin zona horaria
    if fecha.tzinfo is not None:
        fecha = fecha.astimezone(ZONA_HORARIA).replace(tzinfo=None)
    return pd.Timestamp(fecha).floor("s")


def validar_zona(zona: str, campo: str) -> None:
    if zona not in motor().datos.ids_zona:
        raise error_datos(f"la zona '{zona}' no existe. Consulte GET /zonas.", campo)


def r1(x) -> float:
    return round(float(x), 1)


def a_opcion(fila: pd.Series, objetivo: int, id_recomendada: str | None) -> Opcion:
    eta, p90 = r1(fila["eta"]), r1(fila["eta_pesimista"])
    return Opcion(
        id_movil=fila["id_movil"], tipo_movil=fila["tipo_movil"], zona_actual=fila["zona"], estado=fila["estado"],
        compatibilidad=fila["compatibilidad"], espera_min=r1(fila["espera"]),
        tiempo_esperado_min=eta, tiempo_pesimista_min=p90, km=r1(fila["km"]), costo=round(float(fila["costo"])),
        zonas_descubiertas=int(fila["zonas_descubiertas"]), penalidad=r1(fila["penalidad"]),
        puntaje=r1(fila["puntaje"]), cumple_objetivo=cumplimiento(eta, p90, objetivo),
        recomendada=fila["id_movil"] == id_recomendada)


# ------------------------------------------------------------------ endpoints
@app.get("/health", response_model=Salud, tags=["estado"])
def health():
    d = motor().datos
    return Salud(estado="ok", version=config.VERSION, modelo="Red neuronal (Keras) + XGBoost p90",
                 zonas=len(d.zonas), moviles=len(d.moviles), escenarios=len(d.escenarios))


@app.get("/zonas", response_model=list[Zona], tags=["catálogos"])
def zonas():
    return motor().datos.zonas.to_dict(orient="records")


@app.get("/moviles", response_model=list[Movil], tags=["catálogos"])
def moviles():
    return motor().datos.moviles.to_dict(orient="records")


@app.get("/clasificaciones", response_model=list[ClasificacionInfo], tags=["catálogos"])
def clasificaciones():
    return [ClasificacionInfo(codigo=c, nombre=NOMBRE_CLASIFICACION[c], objetivo_min=OBJETIVO[c]) for c in ORDEN]


@app.get("/escenarios", response_model=list[Escenario], tags=["catálogos"])
def escenarios():
    d = motor().datos
    salida = []
    for e in d.escenarios.itertuples():
        flota = d.flota_escenario(e.id_escenario)
        s = d.solicitudes[d.solicitudes["id_escenario"] == e.id_escenario].sort_values("minuto_llegada").iloc[0]
        inicio = pd.Timestamp(e.fecha_hora_inicio)
        salida.append(Escenario(
            id_escenario=e.id_escenario, nombre=e.nombre, descripcion=e.descripcion,
            fecha_hora_inicio=inicio.to_pydatetime(), tipo_dia=e.tipo_dia, duracion_min=int(e.duracion_min),
            resumen={k: int(v) for k, v in flota["estado"].value_counts().items()},
            primera_solicitud={"id_solicitud": s.id_solicitud, "zona_paciente": s.id_zona,
                               "clasificacion": s.clasificacion_inicial,
                               "fecha_hora": (inicio + pd.Timedelta(minutes=int(s.minuto_llegada))).to_pydatetime(),
                               "motivo_consulta": s.motivo_consulta},
            flota=[{k: (None if pd.isna(v) else v) for k, v in r.items()}
                   for r in flota[["id_movil", "tipo_movil", "estado", "zona", "min_para_liberarse", "nota"]]
                   .to_dict(orient="records")]))
    return salida


@app.post("/sugerir", response_model=RespuestaSugerir, tags=["motor"])
def sugerir(sol: SolicitudSugerir):
    m = motor()
    d = m.datos
    validar_zona(sol.zona_paciente, "zona_paciente")
    if sol.id_escenario is not None:
        if sol.id_escenario not in d.ids_escenario:
            raise HTTPException(404, f"El escenario '{sol.id_escenario}' no existe. Consulte GET /escenarios.")
        flota = d.flota_escenario(sol.id_escenario)
    else:
        filas, vistos = [], set()
        tipos = dict(zip(d.moviles["id_movil"], d.moviles["tipo_movil"]))
        for i, mv in enumerate(sol.estado_flota):
            campo = f"estado_flota.{i}"
            if mv.id_movil not in tipos:
                raise error_datos(f"la móvil '{mv.id_movil}' no existe. Consulte GET /moviles.", campo + ".id_movil")
            if mv.id_movil in vistos:
                raise error_datos(f"la móvil '{mv.id_movil}' está repetida.", campo + ".id_movil")
            vistos.add(mv.id_movil)
            validar_zona(mv.zona, campo + ".zona")
            filas.append({"id_movil": mv.id_movil, "tipo_movil": tipos[mv.id_movil], "estado": mv.estado,
                          "zona": mv.zona, "min_para_liberarse": mv.min_para_liberarse})
        flota = pd.DataFrame(filas)

    momento = hora_local(sol.fecha_hora)
    rec, pr, opciones = m.sugerir(sol.zona_paciente, sol.clasificacion, momento, flota)
    objetivo = OBJETIVO[sol.clasificacion]
    id_rec = None if rec is None else rec["id_movil"]
    mensaje = None
    if rec is None:
        mensaje = ("No hay móviles compatibles disponibles ahora ni que se liberen en 60 minutos para esta "
                   "clasificación. Revise el estado de la flota.")
    return RespuestaSugerir(
        zona_paciente=sol.zona_paciente, clasificacion=sol.clasificacion,
        nombre_clasificacion=NOMBRE_CLASIFICACION[sol.clasificacion], objetivo_min=objetivo,
        fecha_hora=momento.to_pydatetime(), id_escenario=sol.id_escenario,
        recomendada=None if rec is None else a_opcion(rec, objetivo, id_rec),
        primer_respondiente=None if pr is None else a_opcion(pr, objetivo, id_rec),
        opciones=[a_opcion(f, objetivo, id_rec) for _, f in opciones.iterrows()],
        mensaje=mensaje, aviso=config.AVISO)


@app.post("/simular", response_model=RespuestaSimular, tags=["presentación"])
def simular(sol: SolicitudSimular):
    """Arma casos al azar (escenario, zona, clasificación y minuto) y los resuelve con el motor."""
    m = motor()
    escenarios = sol.escenarios or sorted(m.datos.ids_escenario)
    for e in escenarios:
        if e not in m.datos.ids_escenario:
            raise error_datos(f"el escenario '{e}' no existe. Consulte GET /escenarios.", "escenarios")
    semilla = sol.semilla if sol.semilla is not None else random.randrange(1_000_000)
    clasificaciones = list(dict.fromkeys(sol.clasificaciones or ORDEN))
    casos = []
    for c in generar_casos(m, sol.cantidad, semilla, clasificaciones, escenarios):
        rec, pr, opciones = resolver(m, c)
        objetivo = OBJETIVO[c["clasificacion"]]
        id_rec = None if rec is None else rec["id_movil"]
        op_rec = None if rec is None else a_opcion(rec, objetivo, id_rec)
        op_pr = None if pr is None else a_opcion(pr, objetivo, id_rec)
        primera = None
        if op_rec is not None:
            primera = op_rec.tiempo_esperado_min
            if op_pr is not None:
                primera = min(primera, op_pr.tiempo_esperado_min)
        casos.append(CasoSimulado(
            numero=c["numero"], id_escenario=c["id_escenario"], nombre_escenario=c["nombre_escenario"],
            zona_paciente=c["zona_paciente"], clasificacion=c["clasificacion"],
            nombre_clasificacion=NOMBRE_CLASIFICACION[c["clasificacion"]], objetivo_min=objetivo,
            fecha_hora=c["fecha_hora"].to_pydatetime(), recomendada=op_rec, primer_respondiente=op_pr,
            primera_llegada_min=primera, opciones=[a_opcion(f, objetivo, id_rec) for _, f in opciones.iterrows()],
            mensaje=None if rec is not None else "Sin móviles compatibles disponibles en 60 minutos."))
    resumen = resumir([c.model_dump() for c in casos])
    return RespuestaSimular(semilla=semilla, resumen=resumen, casos=casos, aviso=config.AVISO)


@app.get("/turno/parametros", response_model=ParametrosTurno, tags=["presentación"])
def turno_parametros():
    """Patrones del histórico (archivo 01) para generar solicitudes realistas en el turno en vivo."""
    d = motor().datos
    return ParametrosTurno(**d.demanda, ocupacion_min=d.ocupacion, minutos_regreso_base=20,
                           nota="Patrones del histórico del 16 de marzo al 30 de abril de 2026 (datos ficticios).")


@app.get("/evaluacion", response_model=RespuestaEvaluacion, tags=["presentación"])
def evaluacion():
    """Los 14 escenarios de referencia: motor frente a despachador (celda 101 del notebook)."""
    if "evaluacion" not in estado:
        t = comparar_escenarios(motor())
        filas = [{k: (None if (isinstance(v, float) and pd.isna(v)) else v) for k, v in r.items()}
                 for r in t.to_dict(orient="records")]
        estado["evaluacion"] = RespuestaEvaluacion(
            filas=filas,
            llegada_promedio_motor=round(float(t["llegada_motor"].mean()), 1),
            llegada_promedio_despachador=round(float(t["llegada_despachador"].mean()), 1),
            cumplen_motor=int(t["cumple_motor"].sum()), cumplen_despachador=int(t["cumple_despachador"].sum()),
            nota="Primera solicitud de cada escenario. Los tiempos de ambos se estiman con el mismo modelo.")
    return estado["evaluacion"]


@app.get("/metricas", response_model=Metricas, tags=["presentación"])
def metricas():
    """Precisión del modelo en el conjunto de prueba (22 al 30 de abril, días que el modelo no vio)."""
    return estado["metricas"]


@app.post("/predecir", response_model=RespuestaPredecir, tags=["motor"])
def predecir(sol: SolicitudPredecir):
    m = motor()
    d = m.datos
    fila = d.moviles[d.moviles["id_movil"] == sol.id_movil]
    if fila.empty:
        raise error_datos(f"la móvil '{sol.id_movil}' no existe. Consulte GET /moviles.", "id_movil")
    tipo, zona_base = fila.iloc[0]["tipo_movil"], fila.iloc[0]["zona_base"]
    origen = sol.zona_origen or zona_base
    validar_zona(origen, "zona_origen")
    validar_zona(sol.zona_destino, "zona_destino")
    urgente = sol.clasificacion in ("01", "02")
    rol = sol.rol or ("ATENCION_Y_TRASLADO" if urgente and tipo in ("TAM", "TAB") else "ATENCION")
    momento = hora_local(sol.fecha_hora)
    filas = [dict(zona_origen_movil=origen, id_zona=sol.zona_destino, id_movil=sol.id_movil, tipo_movil=tipo,
                  rol=rol, clasificacion_al_asignar=sol.clasificacion)]
    eta, km = m.predecir_llegada(filas, momento)
    p90, _ = m.predecir_llegada(filas, momento, pesimista=True)
    objetivo = OBJETIVO[sol.clasificacion]
    e, p = r1(eta[0]), r1(p90[0])
    return RespuestaPredecir(
        id_movil=sol.id_movil, tipo_movil=tipo, zona_origen=origen, zona_destino=sol.zona_destino,
        clasificacion=sol.clasificacion, rol=rol, fecha_hora=momento.to_pydatetime(),
        tiempo_esperado_min=e, tiempo_pesimista_min=p, km=r1(km[0]), objetivo_min=objetivo,
        cumple_objetivo=cumplimiento(e, p, objetivo), compatibilidad=COMPAT[sol.clasificacion][tipo],
        aviso=config.AVISO)
