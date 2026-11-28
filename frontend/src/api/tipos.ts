// Tipos que reflejan los esquemas del backend (backend/app/schemas.py).
// Las fechas llegan como texto ISO sin zona horaria, por ejemplo "2026-03-19T18:00:00".

export type Clasificacion = "01" | "02" | "07" | "03" | "06";
export type TipoMovil = "TAM" | "TAB" | "VMD";
export type EstadoMovil = "DISPONIBLE" | "RETORNANDO" | "EN_ATENCION" | "EN_TRASLADO" | "FUERA_SERVICIO";
export type Rol = "ATENCION" | "ATENCION_Y_TRASLADO" | "PRIMER_RESPONDIENTE_ESTABILIZACION" | "TRASLADO";
export type Cumple = "sí" | "justo" | "no";
export type FechaISO = string;

export interface Salud {
  estado: "ok";
  version: string;
  modelo: string;
  zonas: number;
  moviles: number;
  escenarios: number;
}

export interface Zona {
  id_zona: string;
  municipio: string;
  comuna: string;
  demanda_relativa: string;
}

export interface Movil {
  id_movil: string;
  tipo_movil: TipoMovil;
  id_base: string;
  nombre_base: string;
  zona_base: string;
  costo_km: number;
  costo_hora: number;
  activo: boolean;
}

export interface ClasificacionInfo {
  codigo: Clasificacion;
  nombre: string;
  objetivo_min: number;
}

export interface MovilEscenario {
  id_movil: string;
  tipo_movil: TipoMovil;
  estado: EstadoMovil;
  zona: string;
  min_para_liberarse: number | null;
  nota: string | null;
}

export interface SolicitudEjemplo {
  id_solicitud: string;
  zona_paciente: string;
  clasificacion: Clasificacion;
  fecha_hora: FechaISO;
  motivo_consulta: string | null;
}

export interface Escenario {
  id_escenario: string;
  nombre: string;
  descripcion: string;
  fecha_hora_inicio: FechaISO;
  tipo_dia: string;
  duracion_min: number;
  resumen: Partial<Record<EstadoMovil, number>>;
  primera_solicitud: SolicitudEjemplo;
  flota: MovilEscenario[];
}

export interface EstadoMovilEntrada {
  id_movil: string;
  estado: EstadoMovil;
  zona: string;
  min_para_liberarse?: number | null;
}

export interface SolicitudSugerir {
  zona_paciente: string;
  clasificacion: Clasificacion;
  fecha_hora: FechaISO;
  id_escenario?: string | null;
  estado_flota?: EstadoMovilEntrada[] | null;
}

export interface Opcion {
  id_movil: string;
  tipo_movil: TipoMovil;
  zona_actual: string;
  estado: EstadoMovil;
  compatibilidad: string;
  espera_min: number;
  tiempo_esperado_min: number;
  tiempo_pesimista_min: number;
  km: number;
  costo: number;
  zonas_descubiertas: number;
  penalidad: number;
  puntaje: number;
  cumple_objetivo: Cumple;
  recomendada: boolean;
}

export interface RespuestaSugerir {
  zona_paciente: string;
  clasificacion: Clasificacion;
  nombre_clasificacion: string;
  objetivo_min: number;
  fecha_hora: FechaISO;
  id_escenario: string | null;
  recomendada: Opcion | null;
  primer_respondiente: Opcion | null;
  /** Las 3 mejores opciones por puntaje (como la tabla del notebook). */
  opciones: Opcion[];
  mensaje: string | null;
  aviso: string;
}

export interface SolicitudPredecir {
  id_movil: string;
  zona_origen?: string | null;
  zona_destino: string;
  clasificacion: Clasificacion;
  fecha_hora: FechaISO;
  rol?: Rol | null;
}

export interface RespuestaPredecir {
  id_movil: string;
  tipo_movil: TipoMovil;
  zona_origen: string;
  zona_destino: string;
  clasificacion: Clasificacion;
  rol: Rol;
  fecha_hora: FechaISO;
  tiempo_esperado_min: number;
  tiempo_pesimista_min: number;
  km: number;
  objetivo_min: number;
  cumple_objetivo: Cumple;
  compatibilidad: string;
  aviso: string;
}

// ------------------------------------------------------------------ /simular
export interface SolicitudSimular {
  cantidad?: number;
  semilla?: number | null;
  clasificaciones?: Clasificacion[] | null;
  escenarios?: string[] | null;
}

export interface CasoSimulado {
  numero: number;
  id_escenario: string;
  nombre_escenario: string;
  zona_paciente: string;
  clasificacion: Clasificacion;
  nombre_clasificacion: string;
  objetivo_min: number;
  fecha_hora: FechaISO;
  recomendada: Opcion | null;
  primer_respondiente: Opcion | null;
  primera_llegada_min: number | null;
  opciones: Opcion[];
  mensaje: string | null;
}

export interface ResumenClasificacion {
  clasificacion: Clasificacion;
  nombre: string;
  objetivo_min: number;
  casos: number;
  cumplen: number;
  primera_llegada_promedio: number | null;
  tiempo_pesimista_promedio: number | null;
  costo_promedio: number;
}

export interface ResumenSimulacion {
  casos: number;
  con_recomendacion: number;
  sin_recomendacion: number;
  /** La primera móvil (ambulancia o VMD primer respondiente) llega dentro del objetivo. */
  primera_llegada_a_tiempo: number;
  pct_primera_llegada_a_tiempo: number | null;
  /** Resultado de la móvil recomendada: sí, justo, no. */
  cumplimiento: Record<Cumple, number>;
  pct_cumple: number | null;
  pct_cumple_pesimista: number | null;
  primera_llegada_promedio: number | null;
  tiempo_esperado_promedio: number | null;
  tiempo_pesimista_promedio: number | null;
  km_promedio: number | null;
  costo_total: number;
  costo_promedio: number | null;
  con_primer_respondiente: number;
  con_preasignacion: number;
  por_tipo: Record<TipoMovil, number>;
  por_clasificacion: ResumenClasificacion[];
}

export interface RespuestaSimular {
  semilla: number;
  resumen: ResumenSimulacion;
  casos: CasoSimulado[];
  aviso: string;
}

// ------------------------------------------------------------------ /turno/parametros
export interface Motivo {
  motivo: string;
  discriminador: string;
  peso: number;
}

export interface ParametrosTurno {
  dias_historico: number;
  /** Promedio de solicitudes en cada hora del día (0 a 23). */
  solicitudes_por_hora: number[];
  clasificacion_inicial: Record<Clasificacion, number>;
  zonas: Record<string, number>;
  motivos: Record<Clasificacion, Motivo[]>;
  ocupacion_min: Record<TipoMovil, number>;
  minutos_regreso_base: number;
  nota: string;
}

// ------------------------------------------------------------------ /evaluacion
export interface FilaEvaluacion {
  escenario: string;
  nombre: string;
  clasificacion: Clasificacion;
  motor: string;
  despachador: string;
  llegada_motor: number;
  llegada_despachador: number;
  objetivo: number;
  cumple_motor: boolean;
  cumple_despachador: boolean;
  comentario_coordinador: string | null;
}

export interface RespuestaEvaluacion {
  filas: FilaEvaluacion[];
  llegada_promedio_motor: number;
  llegada_promedio_despachador: number;
  cumplen_motor: number;
  cumplen_despachador: number;
  nota: string;
}

// ------------------------------------------------------------------ /metricas
export interface Metricas {
  conjunto_prueba: { desde: string; hasta: string; viajes: number; entrenamiento: number; validacion: number };
  red: {
    mae: number;
    p90_error: number;
    r2: number;
    mae_01_02: number;
    mae_otras: number;
    sesgo: number;
    pct_error_menor_2: number;
    pct_error_menor_3: number;
    pct_error_menor_5: number;
    por_clasificacion: { clasificacion: Clasificacion; viajes: number; mae: number; llegada_real_promedio: number }[];
  };
  pesimista: {
    ajuste_min: number;
    cobertura_sin_ajuste: number;
    cobertura: number;
    cobertura_01_02: number;
    margen_promedio_min: number;
  };
  comparacion_modelos: { modelo: string; mae: number; p90_error: number; r2: number; mae_01_02: number;
                         mae_otras: number }[];
  sobreajuste: { modelo: string; entrenamiento: number; validacion: number; prueba: number }[];
}

export interface ErrorApi {
  detalle: string;
  errores?: { campo: string; mensaje: string }[] | null;
}
