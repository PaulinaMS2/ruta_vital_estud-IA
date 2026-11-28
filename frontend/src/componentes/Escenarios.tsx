import { useEffect, useState } from "react";
import { api } from "../api/cliente";
import type { FilaEvaluacion, RespuestaEvaluacion } from "../api/tipos";
import { fmtMin, fmtNum1 } from "../formato";
import { Cargando, Codigo, Estado, MensajeError } from "./comunes";

export function Escenarios() {
  const [datos, setDatos] = useState<RespuestaEvaluacion | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.evaluacion().then(setDatos).catch((e: Error) => setError(e.message));
  }, []);

  return (
    <div className="vista">
      <header className="vista-cabeza">
        <h1>Escenarios del reto</h1>
        <p>
          Los 14 casos de prueba del archivo 06. Para la primera solicitud de cada uno se compara la móvil que sugiere
          Ruta Vital con la que envió el despachador; los tiempos de ambas se estiman con el mismo modelo.
        </p>
      </header>
      {error ? <MensajeError titulo="No se pudo cargar la comparación" texto={error} />
        : !datos ? <Cargando texto="Resolviendo los 14 escenarios…" />
        : <Contenido d={datos} />}
    </div>
  );
}

function Contenido({ d }: { d: RespuestaEvaluacion }) {
  const n = d.filas.length;
  const ahorro = d.llegada_promedio_despachador - d.llegada_promedio_motor;
  const iguales = d.filas.filter((f) => f.motor.split(" ")[0] === f.despachador).length;
  return (
    <>
      <p className="conclusion">
        Con Ruta Vital la primera móvil llega en promedio en <b className="mono">{fmtMin(d.llegada_promedio_motor)}</b>,{" "}
        {fmtNum1(ahorro)} min antes que con la decisión del despachador ({fmtMin(d.llegada_promedio_despachador)}).
        Cumple el objetivo en <b>{d.cumplen_motor} de {n}</b> escenarios; el despachador, en {d.cumplen_despachador}.
        En {iguales} escenarios ambos eligieron la misma móvil.
      </p>

      <section className="bloque">
        <Grafico filas={d.filas} />
      </section>

      <section className="bloque">
        <h3>Detalle por escenario</h3>
        <div className="tabla-marco">
          <table>
            <thead>
              <tr>
                <th scope="col">Escenario</th>
                <th scope="col">Clasificación</th>
                <th scope="col">Ruta Vital</th>
                <th scope="col">Despachador</th>
                <th scope="col">Comentario del coordinador</th>
              </tr>
            </thead>
            <tbody>
              {d.filas.map((f) => (
                <tr key={f.escenario}>
                  <th scope="row"><span className="id">{f.escenario}</span><div className="tenue">{f.nombre}</div></th>
                  <td className="sin-corte"><Codigo codigo={f.clasificacion} /><div className="tenue mono">objetivo {f.objetivo} min</div></td>
                  <td><Decision movil={f.motor} llegada={f.llegada_motor} cumple={f.cumple_motor} /></td>
                  <td><Decision movil={f.despachador} llegada={f.llegada_despachador} cumple={f.cumple_despachador} /></td>
                  <td className="comentario">{f.comentario_coordinador ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Decision({ movil, llegada, cumple }: { movil: string; llegada: number; cumple: boolean }) {
  return (
    <div className="decision">
      <span className="id">{movil}</span>
      <span><span className="mono">{fmtMin(llegada)}</span> <Estado tono={cumple ? "bien" : "mal"}>{cumple ? "Cumple" : "No cumple"}</Estado></span>
    </div>
  );
}

function Grafico({ filas }: { filas: FilaEvaluacion[] }) {
  const [activa, setActiva] = useState<string | null>(null);
  const maxValor = Math.max(...filas.flatMap((f) => [f.llegada_motor, f.llegada_despachador]));
  const max = Math.ceil((maxValor + 5) / 10) * 10;
  const marcas = Array.from({ length: max / 10 + 1 }, (_, i) => i * 10);
  const x = (v: number) => `${(Math.min(v, max) / max) * 100}%`;

  return (
    <figure className="grafico">
      <figcaption>
        <h3>Minutos hasta que llega la primera móvil</h3>
        <ul className="leyenda">
          <li><i className="punto p-motor" aria-hidden="true" /> Ruta Vital</li>
          <li><i className="punto p-despachador" aria-hidden="true" /> Despachador</li>
          <li><i className="raya-objetivo" aria-hidden="true" /> Objetivo</li>
        </ul>
      </figcaption>
      <div className="g-filas">
        <div className="g-fila g-eje" aria-hidden="true">
          <span />
          <div className="g-pista">{marcas.map((m) => <span key={m} className="g-tick mono" style={{ left: x(m) }}>{m}</span>)}</div>
        </div>
        {filas.map((f) => {
          const a = Math.min(f.llegada_motor, f.llegada_despachador);
          const b = Math.max(f.llegada_motor, f.llegada_despachador);
          return (
            <div key={f.escenario} className={`g-fila${activa === f.escenario ? " activa" : ""}`} tabIndex={0}
                 role="img" aria-label={`${f.escenario}: Ruta Vital ${fmtMin(f.llegada_motor)}, despachador ${fmtMin(f.llegada_despachador)}, objetivo ${f.objetivo} min`}
                 onMouseEnter={() => setActiva(f.escenario)} onMouseLeave={() => setActiva(null)}
                 onFocus={() => setActiva(f.escenario)} onBlur={() => setActiva(null)}>
              <span className="g-nombre id">{f.escenario} <span className="tenue">{f.clasificacion}</span></span>
              <div className="g-pista">
                {marcas.map((m) => <span key={m} className="g-rejilla" style={{ left: x(m) }} />)}
                {f.objetivo <= max
                  ? <span className="g-objetivo" style={{ left: x(f.objetivo) }} />
                  : <span className="g-objetivo-fuera tenue">objetivo {f.objetivo} →</span>}
                <span className="g-union" style={{ left: x(a), width: `calc(${x(b)} - ${x(a)})` }} />
                <span className="g-punto p-despachador" style={{ left: x(f.llegada_despachador) }} />
                <span className="g-punto p-motor" style={{ left: x(f.llegada_motor) }} />
                {activa === f.escenario && (
                  <div className="g-tooltip" style={{ left: x(b) }}>
                    <b>{f.escenario}, {f.nombre.toLowerCase()}</b>
                    <span><i className="punto p-motor" /> Ruta Vital ({f.motor}): {fmtMin(f.llegada_motor)}</span>
                    <span><i className="punto p-despachador" /> Despachador ({f.despachador}): {fmtMin(f.llegada_despachador)}</span>
                    <span>Objetivo: {f.objetivo} min</span>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </figure>
  );
}
