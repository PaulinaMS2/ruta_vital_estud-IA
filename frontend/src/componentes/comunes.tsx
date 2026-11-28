import type { Clasificacion, Cumple, TipoMovil } from "../api/tipos";
import { fmtNum1, NOMBRE_CLASIF, NOMBRE_TIPO } from "../formato";

// ------------------------------------------------------------------ código de clasificación (color Manchester)
export function Codigo({ codigo, nombre = true }: { codigo: Clasificacion; nombre?: boolean }) {
  return (
    <span className="codigo">
      <span className={`codigo-color m-${codigo}`} aria-hidden="true" />
      <span className="id">{codigo}</span>
      {nombre && <span>{NOMBRE_CLASIF[codigo]}</span>}
    </span>
  );
}

// ------------------------------------------------------------------ móvil
export function Movil({ id, tipo }: { id: string; tipo: TipoMovil }) {
  return (
    <span className="movil" title={NOMBRE_TIPO[tipo]}>
      <span className="id movil-id">{id}</span>
      <span className={`movil-tipo t-${tipo}`}>{tipo}</span>
    </span>
  );
}

// ------------------------------------------------------------------ estado (texto + forma, nunca solo color)
export type Tono = "bien" | "alerta" | "mal" | "neutro";
const GLIFO: Record<Tono, string> = { bien: "✓", alerta: "!", mal: "✕", neutro: "·" };

export function Estado({ tono, children }: { tono: Tono; children: React.ReactNode }) {
  return (
    <span className={`estado e-${tono}`}>
      <span className="estado-glifo" aria-hidden="true">{GLIFO[tono]}</span>
      <span>{children}</span>
    </span>
  );
}

export const TONO_CUMPLE: Record<Cumple, Tono> = { "sí": "bien", justo: "alerta", no: "mal" };
export const TEXTO_CUMPLE_CORTO: Record<Cumple, string> = { "sí": "A tiempo", justo: "Justo", no: "Tarde" };

// ------------------------------------------------------------------ regla de tiempo: esperado, pesimista y objetivo
export function ReglaTiempo({ esperado, pesimista, objetivo }: { esperado: number; pesimista: number; objetivo: number }) {
  const max = Math.max(objetivo, pesimista) * 1.12;
  const paso = max > 120 ? 30 : max > 60 ? 15 : max > 25 ? 10 : 5;
  const marcas = Array.from({ length: Math.floor(max / paso) + 1 }, (_, i) => i * paso);
  const x = (v: number) => `${(v / max) * 100}%`;
  return (
    <figure className="regla" aria-label={`Tiempo esperado ${fmtNum1(esperado)} min, pesimista ${fmtNum1(pesimista)} min, objetivo ${objetivo} min`}>
      <div className="regla-pista">
        <span className="regla-pesimista" style={{ width: x(pesimista) }} />
        <span className="regla-esperado" style={{ width: x(esperado) }} />
        <span className="regla-objetivo" style={{ left: x(objetivo) }}><span>Objetivo {objetivo} min</span></span>
      </div>
      <div className="regla-eje" aria-hidden="true">
        {marcas.map((m) => <span key={m} style={{ left: x(m) }}>{m}</span>)}
      </div>
      <figcaption className="regla-leyenda">
        <span><i className="ley-esperado" aria-hidden="true" />Esperado <b className="mono">{fmtNum1(esperado)} min</b></span>
        <span><i className="ley-pesimista" aria-hidden="true" />Pesimista <b className="mono">{fmtNum1(pesimista)} min</b></span>
      </figcaption>
    </figure>
  );
}

// ------------------------------------------------------------------ carga y error
export function Cargando({ texto, lento }: { texto: string; lento?: boolean }) {
  return (
    <div className="cargando" aria-live="polite" aria-busy="true">
      <span className="girador" aria-hidden="true" />
      <div>
        <p>{texto}</p>
        {lento && <p className="tenue">Está tardando más de lo normal: el servidor puede estar despertando.</p>}
      </div>
    </div>
  );
}

export function MensajeError({ titulo, texto }: { titulo: string; texto: string }) {
  return (
    <div className="aviso aviso-error" role="alert">
      <p><strong>{titulo}.</strong> {texto}</p>
    </div>
  );
}
