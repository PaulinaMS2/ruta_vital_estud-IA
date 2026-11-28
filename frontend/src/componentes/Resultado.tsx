import type { Opcion, RespuestaSugerir, Zona } from "../api/tipos";
import { fmtFechaHora, fmtKm, fmtMin, fmtPesos, NOMBRE_CLASIF, NOMBRE_TIPO } from "../formato";
import { Codigo, Estado, Movil, ReglaTiempo, TEXTO_CUMPLE_CORTO, TONO_CUMPLE } from "./comunes";

export const nombreZona = (zonas: Zona[], id: string) => {
  const z = zonas.find((x) => x.id_zona === id);
  return z ? `${z.comuna.replace(/^\d+\s*-\s*/, "")}, ${z.municipio}` : id;
};

const ESTADO_LARGO = {
  "sí": "Llega a tiempo, incluso en el tiempo pesimista",
  justo: "Justo: el tiempo esperado cumple, el pesimista no",
  no: "No llega a tiempo",
} as const;

/** Una frase que explica por qué el motor eligió esta móvil frente a la más rápida. */
function porQue(r: RespuestaSugerir): string | null {
  const rec = r.recomendada;
  if (!rec || r.opciones.length < 2) return null;
  const rapida = [...r.opciones].sort((a, b) => a.tiempo_esperado_min - b.tiempo_esperado_min)[0];
  if (rapida.id_movil === rec.id_movil) {
    return "Es la que llega primero entre las opciones compatibles.";
  }
  const dif = rec.tiempo_esperado_min - rapida.tiempo_esperado_min;
  const clasif = NOMBRE_CLASIF[r.clasificacion].toLowerCase();
  if (rapida.zonas_descubiertas > rec.zonas_descubiertas) {
    return `${rapida.id_movil} llega ${fmtMin(dif)} antes, pero dejaría ${rapida.zonas_descubiertas} ` +
      `zona${rapida.zonas_descubiertas > 1 ? "s" : ""} de alta demanda sin una ambulancia a menos de 20 min.`;
  }
  if (rapida.compatibilidad !== "PREFERIDA" && rec.compatibilidad === "PREFERIDA") {
    return `${rapida.id_movil} llega ${fmtMin(dif)} antes, pero para una ${clasif} se prefiere ` +
      `${NOMBRE_TIPO[rec.tipo_movil].toLowerCase()} (${rec.tipo_movil}).`;
  }
  if (rec.costo < rapida.costo) {
    return `${rapida.id_movil} llega ${fmtMin(dif)} antes, pero ${rec.id_movil} cuesta ` +
      `${fmtPesos(rapida.costo - rec.costo)} menos. Si la diferencia de tiempo es pequeña, se prefiere la más económica.`;
  }
  return `${rec.id_movil} tiene el mejor balance entre tiempo, tipo de móvil y costo.`;
}

export function Resultado({ respuesta: r, zonas }: { respuesta: RespuestaSugerir; zonas: Zona[] }) {
  const rec = r.recomendada;
  const vmd = r.primer_respondiente;
  return (
    <section className="resultado" aria-live="polite">
      <p className="contexto">
        <Codigo codigo={r.clasificacion} /> en <b>{nombreZona(zonas, r.zona_paciente)}</b>
        <span className="tenue"> · {fmtFechaHora(r.fecha_hora)} · objetivo {r.objetivo_min} min</span>
      </p>

      {!rec ? (
        <div className="aviso aviso-error" role="alert"><p><strong>Sin móvil sugerida.</strong> {r.mensaje}</p></div>
      ) : (
        <article className="sugerencia">
          <header className="sugerencia-cabeza">
            <h2>Enviar <span className="id">{rec.id_movil}</span></h2>
            <Estado tono={TONO_CUMPLE[rec.cumple_objetivo]}>{ESTADO_LARGO[rec.cumple_objetivo]}</Estado>
          </header>
          <p className="sugerencia-sub">
            {NOMBRE_TIPO[rec.tipo_movil]} ({rec.tipo_movil}) · está en {nombreZona(zonas, rec.zona_actual)}
            {rec.espera_min > 0 && <> · ocupada, se libera en {fmtMin(rec.espera_min)} (ya incluido en el tiempo)</>}
          </p>

          <ReglaTiempo esperado={rec.tiempo_esperado_min} pesimista={rec.tiempo_pesimista_min} objetivo={r.objetivo_min} />

          {porQue(r) && <p className="por-que"><b>Por qué esta móvil.</b> {porQue(r)}</p>}

          {vmd && (
            <div className="primer-respondiente">
              <p>
                <b>Envíe también <span className="id">{vmd.id_movil}</span> (VMD) como primer respondiente.</b>{" "}
                Llega en {fmtMin(vmd.tiempo_esperado_min)}, {fmtMin(rec.tiempo_esperado_min - vmd.tiempo_esperado_min)} antes
                que la ambulancia; su médico estabiliza al paciente hasta el traslado.
              </p>
              <Estado tono={TONO_CUMPLE[vmd.cumple_objetivo]}>
                Primera atención en {fmtMin(vmd.tiempo_esperado_min)}: {TEXTO_CUMPLE_CORTO[vmd.cumple_objetivo].toLowerCase()}
              </Estado>
            </div>
          )}

          <dl className="datos">
            <div><dt>Distancia</dt><dd className="mono">{fmtKm(rec.km)}</dd></div>
            <div><dt>Costo estimado</dt><dd className="mono">{fmtPesos(rec.costo)}</dd></div>
            <div><dt>Zonas de alta demanda que deja sin cobertura</dt><dd className="mono">{rec.zonas_descubiertas}</dd></div>
          </dl>
        </article>
      )}

      {r.opciones.length > 0 && (
        <section className="bloque">
          <h3>Opciones evaluadas</h3>
          <TablaOpciones opciones={r.opciones} objetivo={r.objetivo_min} recomendada={rec} zonas={zonas} />
        </section>
      )}
    </section>
  );
}

export function TablaOpciones({ opciones, objetivo, recomendada, zonas }: {
  opciones: Opcion[]; objetivo: number; recomendada: Opcion | null; zonas: Zona[];
}) {
  const fuera = recomendada !== null && !opciones.some((o) => o.recomendada);
  return (
    <>
      <div className="tabla-marco">
        <table>
          <thead>
            <tr>
              <th scope="col">Móvil</th>
              <th scope="col">Está en</th>
              <th scope="col" className="num">Esperado</th>
              <th scope="col" className="num">Pesimista</th>
              <th scope="col">Objetivo {objetivo} min</th>
              <th scope="col" className="num">Costo</th>
            </tr>
          </thead>
          <tbody>
            {opciones.map((o) => (
              <tr key={o.id_movil} className={o.recomendada ? "fila-sugerida" : undefined}>
                <th scope="row">
                  <Movil id={o.id_movil} tipo={o.tipo_movil} />
                  {o.recomendada && <span className="marca-sugerida">Sugerida</span>}
                </th>
                <td>
                  {nombreZona(zonas, o.zona_actual)}
                  {o.espera_min > 0 && <span className="tenue"> · se libera en {fmtMin(o.espera_min)}</span>}
                </td>
                <td className="num mono">{fmtMin(o.tiempo_esperado_min)}</td>
                <td className="num mono">{fmtMin(o.tiempo_pesimista_min)}</td>
                <td><Estado tono={TONO_CUMPLE[o.cumple_objetivo]}>{TEXTO_CUMPLE_CORTO[o.cumple_objetivo]}</Estado></td>
                <td className="num mono">{fmtPesos(o.costo)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {fuera && (
        <p className="ayuda">
          La sugerida ({recomendada.id_movil}) no aparece aquí: llega en un tiempo parecido y cuesta menos que estas.
        </p>
      )}
    </>
  );
}
