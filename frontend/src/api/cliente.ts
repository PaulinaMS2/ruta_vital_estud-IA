import type {
  ClasificacionInfo, ErrorApi, Escenario, Metricas, Movil, ParametrosTurno, RespuestaEvaluacion, RespuestaPredecir,
  RespuestaSimular, RespuestaSugerir, Salud, SolicitudPredecir, SolicitudSimular, SolicitudSugerir, Zona,
} from "./tipos";

export const API_URL = (import.meta.env.VITE_API_URL ?? "").trim().replace(/\/+$/, "");

export class ErrorDeApi extends Error {
  constructor(mensaje: string, public estado?: number) {
    super(mensaje);
  }
}

async function pedir<T>(ruta: string, opciones: RequestInit = {}, tiempoMaximoMs = 90_000): Promise<T> {
  if (!API_URL) {
    throw new ErrorDeApi("Falta configurar VITE_API_URL con la dirección del backend.");
  }
  const control = new AbortController();
  const temporizador = setTimeout(() => control.abort(), tiempoMaximoMs);
  let respuesta: Response;
  try {
    respuesta = await fetch(API_URL + ruta, {
      ...opciones,
      signal: control.signal,
      headers: { "Content-Type": "application/json", ...(opciones.headers ?? {}) },
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") {
      throw new ErrorDeApi("El servidor tardó demasiado en responder. Intente de nuevo.");
    }
    throw new ErrorDeApi("No se pudo conectar con el servidor. Revise su conexión o intente de nuevo.");
  } finally {
    clearTimeout(temporizador);
  }
  if (!respuesta.ok) {
    let detalle = `El servidor respondió con un error (${respuesta.status}).`;
    try {
      const cuerpo = (await respuesta.json()) as ErrorApi;
      if (cuerpo?.detalle) detalle = cuerpo.detalle;
    } catch {
      /* respuesta sin JSON */
    }
    throw new ErrorDeApi(detalle, respuesta.status);
  }
  return (await respuesta.json()) as T;
}

const post = (cuerpo: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(cuerpo) });

export const api = {
  salud: (tiempoMaximoMs?: number) => pedir<Salud>("/health", {}, tiempoMaximoMs),
  zonas: () => pedir<Zona[]>("/zonas"),
  moviles: () => pedir<Movil[]>("/moviles"),
  clasificaciones: () => pedir<ClasificacionInfo[]>("/clasificaciones"),
  escenarios: () => pedir<Escenario[]>("/escenarios"),
  sugerir: (s: SolicitudSugerir) => pedir<RespuestaSugerir>("/sugerir", post(s)),
  predecir: (s: SolicitudPredecir) => pedir<RespuestaPredecir>("/predecir", post(s)),
  simular: (s: SolicitudSimular) => pedir<RespuestaSimular>("/simular", post(s), 180_000),
  evaluacion: () => pedir<RespuestaEvaluacion>("/evaluacion"),
  metricas: () => pedir<Metricas>("/metricas"),
  turnoParametros: () => pedir<ParametrosTurno>("/turno/parametros"),
};
