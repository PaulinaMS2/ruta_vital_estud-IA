"""Esquemas de entrada y salida de la API (pydantic). Los mensajes de error están en español."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Clasificacion = Literal["01", "02", "07", "03", "06"]
TipoMovil = Literal["TAM", "TAB", "VMD"]
EstadoMovil = Literal["DISPONIBLE", "RETORNANDO", "EN_ATENCION", "EN_TRASLADO", "FUERA_SERVICIO"]
Rol = Literal["ATENCION", "ATENCION_Y_TRASLADO", "PRIMER_RESPONDIENTE_ESTABILIZACION", "TRASLADO"]
Cumple = Literal["sí", "justo", "no"]

EJEMPLO_SUGERIR = {"zona_paciente": "Z-MED-01-02", "clasificacion": "01", "fecha_hora": "2026-03-19T18:00:00",
                   "id_escenario": "ESC-02"}


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ------------------------------------------------------------------ catálogos
class Zona(BaseModel):
    id_zona: str
    municipio: str
    comuna: str
    demanda_relativa: str


class Movil(BaseModel):
    id_movil: str
    tipo_movil: TipoMovil
    id_base: str
    nombre_base: str
    zona_base: str
    costo_km: float
    costo_hora: float
    activo: bool


class ClasificacionInfo(BaseModel):
    codigo: Clasificacion
    nombre: str
    objetivo_min: int


class MovilEscenario(BaseModel):
    id_movil: str
    tipo_movil: TipoMovil
    estado: EstadoMovil
    zona: str
    min_para_liberarse: float | None
    nota: str | None


class SolicitudEjemplo(BaseModel):
    id_solicitud: str
    zona_paciente: str
    clasificacion: Clasificacion
    fecha_hora: datetime
    motivo_consulta: str | None


class Escenario(BaseModel):
    id_escenario: str
    nombre: str
    descripcion: str
    fecha_hora_inicio: datetime
    tipo_dia: str
    duracion_min: int
    resumen: dict[str, int] = Field(description="Cantidad de móviles por estado")
    primera_solicitud: SolicitudEjemplo
    flota: list[MovilEscenario]


class Salud(BaseModel):
    estado: Literal["ok"]
    version: str
    modelo: str
    zonas: int
    moviles: int
    escenarios: int


# ------------------------------------------------------------------ /sugerir
class EstadoMovilEntrada(Entrada):
    id_movil: str = Field(description="Por ejemplo MOV-014")
    estado: EstadoMovil
    zona: str = Field(description="Zona donde está la móvil ahora (no su base)")
    min_para_liberarse: float | None = Field(
        default=None, ge=0, description="Solo para móviles ocupadas: minutos que faltan para que se liberen")


class SolicitudSugerir(Entrada):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [EJEMPLO_SUGERIR]})

    zona_paciente: str = Field(description="Zona del paciente, por ejemplo Z-MED-01-02")
    clasificacion: Clasificacion
    fecha_hora: datetime = Field(description="Fecha y hora de la asignación, por ejemplo 2026-03-19T18:00:00")
    id_escenario: str | None = Field(default=None, description="Escenario del archivo 06 para el estado de la flota")
    estado_flota: list[EstadoMovilEntrada] | None = Field(
        default=None, description="Estado de la flota enviado directamente (en lugar de un escenario)")

    @model_validator(mode="after")
    def una_fuente_de_flota(self):
        if (self.id_escenario is None) == (self.estado_flota is None):
            raise ValueError("Envíe un escenario (id_escenario) o un estado de flota (estado_flota), pero no ambos.")
        if self.estado_flota is not None and len(self.estado_flota) == 0:
            raise ValueError("El estado de la flota está vacío: incluya al menos una móvil.")
        return self


class Opcion(BaseModel):
    id_movil: str
    tipo_movil: TipoMovil
    zona_actual: str
    estado: EstadoMovil
    compatibilidad: str = Field(description="PREFERIDA, PERMITIDA, NO_RECOMENDADA o SOLO_ESTABILIZACION")
    espera_min: float = Field(description="Minutos hasta que se libere (0 si está libre)")
    tiempo_esperado_min: float
    tiempo_pesimista_min: float
    km: float
    costo: float = Field(description="Costo estimado del servicio en pesos")
    zonas_descubiertas: int = Field(description="Zonas de demanda ALTA que quedarían sin ambulancia a 20 min")
    penalidad: float
    puntaje: float = Field(description="Tiempo esperado + penalidades; menor es mejor")
    cumple_objetivo: Cumple
    recomendada: bool


class RespuestaSugerir(BaseModel):
    zona_paciente: str
    clasificacion: Clasificacion
    nombre_clasificacion: str
    objetivo_min: int
    fecha_hora: datetime
    id_escenario: str | None
    recomendada: Opcion | None
    primer_respondiente: Opcion | None = Field(
        description="VMD que llega 12 min o más antes que la ambulancia (regla R04); null si no aplica")
    opciones: list[Opcion] = Field(description="Las 3 mejores opciones ordenadas por puntaje (como en el notebook)")
    mensaje: str | None
    aviso: str


# ------------------------------------------------------------------ /predecir
class SolicitudPredecir(Entrada):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{
        "id_movil": "MOV-014", "zona_origen": "Z-MED-04-01", "zona_destino": "Z-MED-01-02",
        "clasificacion": "01", "fecha_hora": "2026-03-19T18:12:00"}]})

    id_movil: str
    zona_origen: str | None = Field(default=None, description="Zona actual de la móvil; si se omite, la de su base")
    zona_destino: str = Field(description="Zona del paciente")
    clasificacion: Clasificacion
    fecha_hora: datetime
    rol: Rol | None = Field(default=None, description="Si se omite: ATENCION_Y_TRASLADO para TAM/TAB en 01 y 02; "
                                                      "ATENCION en los demás casos (igual que el motor)")


class RespuestaPredecir(BaseModel):
    id_movil: str
    tipo_movil: TipoMovil
    zona_origen: str
    zona_destino: str
    clasificacion: Clasificacion
    rol: Rol
    fecha_hora: datetime
    tiempo_esperado_min: float
    tiempo_pesimista_min: float
    km: float
    objetivo_min: int
    cumple_objetivo: Cumple
    compatibilidad: str
    aviso: str


# ------------------------------------------------------------------ /simular
class SolicitudSimular(Entrada):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"cantidad": 10, "semilla": 2026}]})

    cantidad: int = Field(default=10, ge=1, le=30, description="Número de casos al azar (1 a 30)")
    semilla: int | None = Field(default=None, ge=0, le=999_999,
                                description="Para repetir la misma simulación; si se omite se elige una al azar")
    clasificaciones: list[Clasificacion] | None = Field(
        default=None, min_length=1, description="Clasificaciones a sortear; por defecto, las cinco")
    escenarios: list[str] | None = Field(
        default=None, min_length=1, description="Escenarios a sortear; por defecto, los catorce")


class CasoSimulado(BaseModel):
    numero: int
    id_escenario: str
    nombre_escenario: str
    zona_paciente: str
    clasificacion: Clasificacion
    nombre_clasificacion: str
    objetivo_min: int
    fecha_hora: datetime
    recomendada: Opcion | None
    primer_respondiente: Opcion | None
    primera_llegada_min: float | None = Field(
        description="Llega primero: la recomendada o la VMD primer respondiente, la que sea antes")
    opciones: list[Opcion]
    mensaje: str | None


class ResumenClasificacion(BaseModel):
    clasificacion: Clasificacion
    nombre: str
    objetivo_min: int
    casos: int
    cumplen: int = Field(description="Casos con la primera llegada dentro del objetivo")
    primera_llegada_promedio: float | None
    tiempo_pesimista_promedio: float | None
    costo_promedio: float


class ResumenSimulacion(BaseModel):
    casos: int
    con_recomendacion: int
    sin_recomendacion: int
    primera_llegada_a_tiempo: int = Field(
        description="Casos en que la primera móvil (ambulancia o VMD primer respondiente) llega dentro del objetivo")
    pct_primera_llegada_a_tiempo: float | None
    cumplimiento: dict[Cumple, int] = Field(description="Ambulancia/móvil recomendada: sí, justo, no")
    pct_cumple: float | None = Field(description="% de casos cuyo tiempo esperado cumple el objetivo (sí + justo)")
    pct_cumple_pesimista: float | None = Field(description="% de casos que cumplen incluso con el tiempo pesimista")
    primera_llegada_promedio: float | None
    tiempo_esperado_promedio: float | None
    tiempo_pesimista_promedio: float | None
    km_promedio: float | None
    costo_total: float
    costo_promedio: float | None
    con_primer_respondiente: int
    con_preasignacion: int
    por_tipo: dict[TipoMovil, int]
    por_clasificacion: list[ResumenClasificacion]


class RespuestaSimular(BaseModel):
    semilla: int
    resumen: ResumenSimulacion
    casos: list[CasoSimulado]
    aviso: str


# ------------------------------------------------------------------ /turno/parametros
class Motivo(BaseModel):
    motivo: str
    discriminador: str
    peso: int


class ParametrosTurno(BaseModel):
    dias_historico: int
    solicitudes_por_hora: list[float] = Field(description="Promedio de solicitudes en cada hora del día (0 a 23)")
    clasificacion_inicial: dict[Clasificacion, float] = Field(description="Proporción de cada clasificación inicial")
    zonas: dict[str, float] = Field(description="Proporción de solicitudes por zona")
    motivos: dict[Clasificacion, list[Motivo]] = Field(description="Motivos más frecuentes por clasificación")
    ocupacion_min: dict[TipoMovil, float] = Field(
        description="Minutos típicos (mediana) desde la asignación hasta que la móvil se libera")
    minutos_regreso_base: int = Field(description="Supuesto: minutos que tarda una móvil liberada en volver a su base")
    nota: str


# ------------------------------------------------------------------ /evaluacion
class FilaEvaluacion(BaseModel):
    escenario: str
    nombre: str
    clasificacion: Clasificacion
    motor: str = Field(description="Móvil sugerida (y VMD primer respondiente si aplica)")
    despachador: str
    llegada_motor: float
    llegada_despachador: float
    objetivo: int
    cumple_motor: bool
    cumple_despachador: bool
    comentario_coordinador: str | None


class RespuestaEvaluacion(BaseModel):
    filas: list[FilaEvaluacion]
    llegada_promedio_motor: float
    llegada_promedio_despachador: float
    cumplen_motor: int
    cumplen_despachador: int
    nota: str


# ------------------------------------------------------------------ /metricas
class MetricasClasificacion(BaseModel):
    clasificacion: Clasificacion
    viajes: int
    mae: float
    llegada_real_promedio: float


class MetricasRed(BaseModel):
    mae: float
    p90_error: float
    r2: float
    mae_01_02: float
    mae_otras: float
    sesgo: float
    pct_error_menor_2: float
    pct_error_menor_3: float
    pct_error_menor_5: float
    por_clasificacion: list[MetricasClasificacion]


class MetricasPesimista(BaseModel):
    ajuste_min: float
    cobertura_sin_ajuste: float
    cobertura: float
    cobertura_01_02: float
    margen_promedio_min: float


class FilaComparacion(BaseModel):
    modelo: str
    mae: float
    p90_error: float
    r2: float
    mae_01_02: float
    mae_otras: float


class FilaSobreajuste(BaseModel):
    modelo: str
    entrenamiento: float
    validacion: float
    prueba: float


class ConjuntoPrueba(BaseModel):
    desde: str
    hasta: str
    viajes: int
    entrenamiento: int
    validacion: int


class Metricas(BaseModel):
    conjunto_prueba: ConjuntoPrueba
    red: MetricasRed
    pesimista: MetricasPesimista
    comparacion_modelos: list[FilaComparacion]
    sobreajuste: list[FilaSobreajuste]


class Error(BaseModel):
    detalle: str
    errores: list[dict] | None = None
