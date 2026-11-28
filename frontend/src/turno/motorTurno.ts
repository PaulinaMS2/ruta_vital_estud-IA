// Turno en vivo: un reloj que avanza minuto a minuto, solicitudes que llegan solas con los patrones del
// histórico y una flota que cambia con cada asignación. Cada solicitud se resuelve con /sugerir del backend
// usando el estado de la flota en ese minuto; la sugerencia se acepta automáticamente.

import { api } from "../api/cliente";
import type { Clasificacion, Escenario, EstadoMovil, Movil, Opcion, ParametrosTurno, TipoMovil } from "../api/tipos";

const MINUTO = 60_000;
const PRIORIDAD: Record<Clasificacion, number> = { "01": 0, "02": 1, "07": 2, "03": 3, "06": 4 };
export const OBJETIVO: Record<Clasificacion, number> = { "01": 15, "02": 20, "07": 45, "03": 90, "06": 180 };
const MAX_REINTENTOS_POR_MINUTO = 6;
const MAX_SOLICITUDES_GUARDADAS = 200;

export interface MovilTurno {
  id_movil: string;
  tipo_movil: TipoMovil;
  estado: EstadoMovil;
  zona: string;
  zona_base: string;
  libera_en: number | null;   // ms del reloj del turno
  regresa_en: number | null;
  atendiendo: string | null;  // id de la solicitud
}

export type EstadoSolicitud = "procesando" | "asignada" | "en_cola" | "error";

export interface SolicitudTurno {
  id: string;
  numero: number;
  llegada: number;
  zona: string;
  clasificacion: Clasificacion;
  motivo: string;
  discriminador: string;
  estado: EstadoSolicitud;
  recomendada: Opcion | null;
  primer_respondiente: Opcion | null;
  asignada_en: number | null;
  espera_cola_min: number;
  primera_llegada_min: number | null;
  a_tiempo: boolean | null;
  error: string | null;
}

export interface Instantanea {
  reloj: number;
  inicio: number;
  flota: MovilTurno[];
  solicitudes: SolicitudTurno[];   // la más reciente primero
  ocupado: boolean;                // esperando respuestas del backend
}

// ------------------------------------------------------------------ azar
function poisson(lambda: number): number {
  const limite = Math.exp(-lambda);
  let k = 0;
  let p = 1;
  do {
    k++;
    p *= Math.random();
  } while (p > limite);
  return k - 1;
}

function elegir<T>(opciones: [T, number][]): T {
  const total = opciones.reduce((s, [, w]) => s + w, 0);
  let r = Math.random() * total;
  for (const [valor, peso] of opciones) {
    r -= peso;
    if (r <= 0) return valor;
  }
  return opciones[opciones.length - 1][0];
}

// ------------------------------------------------------------------ fechas (hora local, sin zona horaria)
export const aFecha = (iso: string) => new Date(iso).getTime();
const dos = (n: number) => String(n).padStart(2, "0");
export function aIso(ms: number): string {
  const d = new Date(ms);
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T${dos(d.getHours())}:${dos(d.getMinutes())}:00`;
}

// ------------------------------------------------------------------ motor del turno
export class MotorTurno {
  private reloj: number;
  private readonly inicio: number;
  private flota: MovilTurno[];
  private solicitudes: SolicitudTurno[] = [];
  private contador = 0;
  private ocupado = false;

  constructor(private p: ParametrosTurno, escenario: Escenario, moviles: Movil[],
              private alCambiar: (i: Instantanea) => void) {
    this.inicio = aFecha(escenario.fecha_hora_inicio);
    this.reloj = this.inicio;
    const base = new Map(moviles.map((m) => [m.id_movil, m.zona_base]));
    this.flota = escenario.flota.map((m) => {
      const ocupada = m.estado === "EN_ATENCION" || m.estado === "EN_TRASLADO";
      return {
        id_movil: m.id_movil, tipo_movil: m.tipo_movil, estado: m.estado, zona: m.zona,
        zona_base: base.get(m.id_movil) ?? m.zona,
        libera_en: ocupada ? this.inicio + (m.min_para_liberarse ?? 30) * MINUTO : null,
        regresa_en: m.estado === "RETORNANDO" ? this.inicio + p.minutos_regreso_base * MINUTO : null,
        atendiendo: null,
      };
    });
    this.publicar();
  }

  instantanea(): Instantanea {
    return { reloj: this.reloj, inicio: this.inicio, ocupado: this.ocupado,
             flota: this.flota.map((m) => ({ ...m })), solicitudes: this.solicitudes.map((s) => ({ ...s })) };
  }

  private publicar() {
    this.alCambiar(this.instantanea());
  }

  /** Avanza un minuto: libera móviles, genera llegadas y resuelve las solicitudes. */
  async avanzar(ritmo: number): Promise<void> {
    if (this.ocupado) return;
    this.reloj += MINUTO;
    const hubo_liberacion = this.actualizarFlota() || this.solicitudes.some((s) => s.estado === "error");
    const hora = new Date(this.reloj).getHours();
    const nuevas = Array.from({ length: poisson((this.p.solicitudes_por_hora[hora] / 60) * ritmo) },
                              () => this.nuevaSolicitud());
    await this.resolver(nuevas, hubo_liberacion);
  }

  /** Fuerza la llegada de una solicitud en este minuto (botón "Llega una solicitud"). */
  async llegaAhora(): Promise<void> {
    if (this.ocupado) return;
    await this.resolver([this.nuevaSolicitud()], false);
  }

  private actualizarFlota(): boolean {
    let libero = false;
    for (const m of this.flota) {
      if (m.libera_en !== null && m.libera_en <= this.reloj) {
        m.estado = "RETORNANDO";
        m.libera_en = null;
        m.atendiendo = null;
        m.regresa_en = this.reloj + this.p.minutos_regreso_base * MINUTO;
        libero = true;
      } else if (m.regresa_en !== null && m.regresa_en <= this.reloj) {
        m.estado = "DISPONIBLE";
        m.zona = m.zona_base;
        m.regresa_en = null;
      }
    }
    return libero;
  }

  private nuevaSolicitud(): SolicitudTurno {
    const clasificacion = elegir(Object.entries(this.p.clasificacion_inicial) as [Clasificacion, number][]);
    const motivo = elegir((this.p.motivos[clasificacion] ?? []).map((m) => [m, m.peso] as [typeof m, number]));
    this.contador++;
    const s: SolicitudTurno = {
      id: `T-${String(this.contador).padStart(3, "0")}`, numero: this.contador, llegada: this.reloj,
      zona: elegir(Object.entries(this.p.zonas)), clasificacion,
      motivo: motivo?.motivo ?? "", discriminador: motivo?.discriminador ?? "",
      estado: "procesando", recomendada: null, primer_respondiente: null, asignada_en: null,
      espera_cola_min: 0, primera_llegada_min: null, a_tiempo: null, error: null,
    };
    this.solicitudes.unshift(s);
    if (this.solicitudes.length > MAX_SOLICITUDES_GUARDADAS) this.solicitudes.pop();
    return s;
  }

  private async resolver(nuevas: SolicitudTurno[], reintentarCola: boolean) {
    const enCola = reintentarCola
      ? this.solicitudes.filter((s) => s.estado === "en_cola" || s.estado === "error")
          .slice(-MAX_REINTENTOS_POR_MINUTO) : [];
    // R01: por prioridad y, a igual prioridad, por orden de llegada
    const pendientes = [...enCola, ...nuevas].sort(
      (a, b) => PRIORIDAD[a.clasificacion] - PRIORIDAD[b.clasificacion] || a.llegada - b.llegada);
    if (pendientes.length === 0) {
      this.publicar();
      return;
    }
    this.ocupado = true;
    this.publicar();
    try {
      for (const s of pendientes) await this.asignar(s);
    } finally {
      this.ocupado = false;
      this.publicar();
    }
  }

  private estadoFlota() {
    return this.flota.map((m) => ({
      id_movil: m.id_movil, estado: m.estado, zona: m.zona,
      min_para_liberarse: m.libera_en === null ? null : Math.max(0, (m.libera_en - this.reloj) / MINUTO),
    }));
  }

  private async asignar(s: SolicitudTurno) {
    try {
      const r = await api.sugerir({ zona_paciente: s.zona, clasificacion: s.clasificacion, fecha_hora: aIso(this.reloj),
                                    estado_flota: this.estadoFlota() });
      s.error = null;
      if (!r.recomendada) {
        s.estado = "en_cola";
        s.espera_cola_min = (this.reloj - s.llegada) / MINUTO;
        return;
      }
      s.estado = "asignada";
      s.recomendada = r.recomendada;
      s.primer_respondiente = r.primer_respondiente;
      s.asignada_en = this.reloj;
      s.espera_cola_min = (this.reloj - s.llegada) / MINUTO;
      const primera = Math.min(r.recomendada.tiempo_esperado_min,
                               r.primer_respondiente?.tiempo_esperado_min ?? Infinity);
      s.primera_llegada_min = s.espera_cola_min + primera;
      s.a_tiempo = s.primera_llegada_min <= OBJETIVO[s.clasificacion];
      this.ocupar(r.recomendada, s);
      if (r.primer_respondiente) this.ocupar(r.primer_respondiente, s);
    } catch (e) {
      s.estado = "error";
      s.error = e instanceof Error ? e.message : "Error al consultar el servidor.";
    }
  }

  /** La móvil queda ocupada su tiempo típico (desde que se libera, si estaba preasignada). */
  private ocupar(op: Opcion, s: SolicitudTurno) {
    const m = this.flota.find((x) => x.id_movil === op.id_movil);
    if (!m) return;
    m.estado = "EN_ATENCION";
    m.zona = s.zona;
    m.regresa_en = null;
    m.atendiendo = s.id;
    m.libera_en = this.reloj + (op.espera_min + this.p.ocupacion_min[op.tipo_movil]) * MINUTO;
  }
}
