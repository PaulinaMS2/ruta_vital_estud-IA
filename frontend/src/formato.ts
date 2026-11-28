import type { Clasificacion, Cumple, EstadoMovil, TipoMovil } from "./api/tipos";

const unDecimal = new Intl.NumberFormat("es-CO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const pesos = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });
const pesosCortos = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", notation: "compact",
                                                      maximumFractionDigits: 1 });
const hastaUnDecimal = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 1 });
const dosDecimales = new Intl.NumberFormat("es-CO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const fmtMin = (x: number) => `${unDecimal.format(x)} min`;
export const fmtNum1 = (x: number) => unDecimal.format(x);
export const fmtNum2 = (x: number) => dosDecimales.format(x);
/** Hasta un decimal, sin ceros sobrantes: 2,04 -> "2"; 2,15 -> "2,2". */
export const fmtNumCorto = (x: number) => hastaUnDecimal.format(x);
export const fmtKm = (x: number) => `${hastaUnDecimal.format(x)} km`;
export const fmtPesos = (x: number) => pesos.format(x);
export const fmtPesosCortos = (x: number) => pesosCortos.format(x);
export const fmtPct = (x: number) => `${hastaUnDecimal.format(x)} %`;

export function fmtFechaHora(iso: string): string {
  return new Date(iso).toLocaleString("es-CO", { weekday: "short", day: "numeric", month: "short",
                                                  hour: "numeric", minute: "2-digit" });
}

export const fmtHora = (iso: string) =>
  new Date(iso).toLocaleTimeString("es-CO", { hour: "numeric", minute: "2-digit" });

/** "2026-03-19T18:00:00" -> "2026-03-19T18:00" (formato de <input type="datetime-local">) */
export const aInputFecha = (iso: string) => iso.slice(0, 16);

export const NOMBRE_TIPO: Record<TipoMovil, string> = {
  TAM: "Ambulancia medicalizada",
  TAB: "Ambulancia básica",
  VMD: "Vehículo médico domiciliario",
};

export const NOMBRE_ESTADO: Record<EstadoMovil, string> = {
  DISPONIBLE: "Disponible",
  RETORNANDO: "Retornando",
  EN_ATENCION: "En atención",
  EN_TRASLADO: "En traslado",
  FUERA_SERVICIO: "Fuera de servicio",
};

export const NOMBRE_CLASIF: Record<Clasificacion, string> = {
  "01": "Emergencia", "02": "Urgencia", "07": "Priorizado", "03": "Consulta", "06": "Consulta banal",
};

export const TEXTO_CUMPLE: Record<Cumple, { etiqueta: string; explicacion: (obj: number) => string }> = {
  "sí": {
    etiqueta: "Cumple",
    explicacion: (obj) => `Llega dentro de ${obj} min incluso con el tiempo pesimista.`,
  },
  justo: {
    etiqueta: "Justo",
    explicacion: (obj) => `El tiempo esperado está dentro de ${obj} min, pero el tiempo pesimista lo supera.`,
  },
  no: {
    etiqueta: "No cumple",
    explicacion: (obj) => `El tiempo esperado supera el objetivo de ${obj} min.`,
  },
};

export const NOMBRE_COMPATIBILIDAD: Record<string, string> = {
  PREFERIDA: "Preferida",
  PERMITIDA: "Permitida",
  NO_RECOMENDADA: "No recomendada",
  SOLO_ESTABILIZACION: "Solo estabilización",
};
