import { useEffect, useState } from "react";
import { api } from "../api/cliente";
import type { Metricas, Opcion, RespuestaEvaluacion, RespuestaSugerir } from "../api/tipos";
import { fmtNum1, fmtNum2, fmtNumCorto } from "../formato";
import { Cargando, MensajeError, Movil } from "./comunes";

const ELEGIDO = "Red neuronal";

/** Solicitud ESC-02-S04 del reto: emergencia 01 en Popular, jueves 19 de marzo a las 18:12. */
const CASO_EJEMPLO = {
  zona_paciente: "Z-MED-01-02", clasificacion: "01", fecha_hora: "2026-03-19T18:12:00", id_escenario: "ESC-02",
} as const;

/** Imágenes que se ponen en frontend/public/pitch/. Mientras falten se muestra un recuadro vacío. */
const IMAGENES = [
  { src: "/pitch/comparacion-escenarios.png", titulo: "Comparación por escenario", estimado: false },
  { src: "/pitch/historico.png", titulo: "Histórico", estimado: true },
];

function useDatos<T>(cargar: () => Promise<T>) {
  const [datos, setDatos] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { cargar().then(setDatos).catch((e: Error) => setError(e.message)); }, []);
  return { datos, error };
}

export function Info() {
  const metricas = useDatos(api.metricas);
  const evaluacion = useDatos(api.evaluacion);
  const ejemplo = useDatos(() => api.sugerir(CASO_EJEMPLO));

  return (
    <div className="vista vista-texto">
      <header className="vista-cabeza">
        <h1>Cómo funciona Ruta Vital</h1>
        <p>El problema, los resultados, cómo decide la herramienta y qué tan preciso es su modelo.</p>
      </header>

      <section className="texto">
        <h2>El problema</h2>
        <div className="cifra-grande">
          <span className="cifra-valor mono">25,7 %</span>
          <span className="cifra-texto">de las emergencias 01 recibe la móvil en menos de 15 minutos</span>
        </div>
        <p>En las 01 no hay cola: el tiempo se va en el viaje, así que elegir bien la móvil es lo que más pesa.</p>
      </section>

      <section className="texto texto-ancho">
        <h2>Resultados</h2>
        {evaluacion.error ? <MensajeError titulo="No se pudo cargar la evaluación" texto={evaluacion.error} />
          : !evaluacion.datos ? <Cargando texto="Cargando los 14 escenarios…" />
          : <Resultados ev={evaluacion.datos} />}
        <div className="pitch-imagenes">
          {IMAGENES.map((img) => <Imagen key={img.src} {...img} />)}
        </div>
      </section>

      <section className="texto texto-ancho">
        <h2>Cómo decide</h2>
        <ol className="pasos">
          {PASOS.map((p, i) => (
            <li key={p.titulo} className="paso">
              <div className="paso-cabeza">
                <span className="paso-numero mono" aria-hidden="true">{i + 1}</span>
                <span className="paso-icono" aria-hidden="true">{p.icono}</span>
              </div>
              <h3>{p.titulo}</h3>
              <p>{p.texto}</p>
            </li>
          ))}
        </ol>
        <p className="destacado">La decisión final siempre es del despachador</p>
      </section>

      <section className="texto texto-ancho">
        {ejemplo.error ? <MensajeError titulo="No se pudo cargar el ejemplo" texto={ejemplo.error} />
          : !ejemplo.datos ? <Cargando texto="Calculando el ejemplo…" />
          : <Ejemplo r={ejemplo.datos} />}
      </section>

      {metricas.error ? <MensajeError titulo="No se pudieron cargar las métricas" texto={metricas.error} />
        : !metricas.datos ? <Cargando texto="Cargando la precisión del modelo…" /> : <Precision m={metricas.datos} />}

      <section className="texto">
        <h2>Límites</h2>
        <p>
          Datos ficticios de seis semanas. Ruta Vital mejora la elección de la móvil, pero no el triaje: en las 01,
          la llamada y la clasificación ya toman unos 5 minutos.
        </p>
      </section>
    </div>
  );
}

// ------------------------------------------------------------------ resultados
function Resultados({ ev }: { ev: RespuestaEvaluacion }) {
  const total = ev.filas.length;
  return (
    <>
      <p>En los {total} escenarios del reto, frente a la decisión del despachador:</p>
      <div className="cifras-pitch">
        <div className="cifra-grande">
          <span className="cifra-valor mono">{fmtNum1(ev.llegada_promedio_motor)} min</span>
          <span className="cifra-texto">de llegada en promedio, frente a {fmtNum1(ev.llegada_promedio_despachador)} del despachador</span>
        </div>
        <div className="cifra-grande">
          <span className="cifra-valor mono">{ev.cumplen_motor} de {total}</span>
          <span className="cifra-texto">cumplen el objetivo, frente a {ev.cumplen_despachador} del despachador</span>
        </div>
      </div>
    </>
  );
}

function Imagen({ src, titulo, estimado }: { src: string; titulo: string; estimado: boolean }) {
  const [falta, setFalta] = useState(false);
  return (
    <figure className="pitch-imagen">
      <figcaption>
        <h3>{titulo}</h3>
        {estimado && <span className="etiqueta">Estimado</span>}
      </figcaption>
      {falta ? (
        <div className="imagen-pendiente">
          <span>Imagen pendiente</span>
          <span className="id ayuda">frontend/public{src}</span>
        </div>
      ) : (
        <img src={src} alt={titulo} loading="lazy" onError={() => setFalta(true)} />
      )}
    </figure>
  );
}

// ------------------------------------------------------------------ cómo decide
const ICONO = { width: 22, height: 22, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
                strokeWidth: 1.7, strokeLinecap: "round", strokeLinejoin: "round" } as const;

const PASOS = [
  {
    titulo: "Filtra",
    texto: "Descarta las móviles fuera de servicio y las que no sirven para la clasificación.",
    icono: <svg {...ICONO}><path d="M4 5h16l-6 7.5V19l-4-2v-4.5z" /></svg>,
  },
  {
    titulo: "Estima",
    texto: "Una red neuronal calcula cuánto tarda cada móvil en llegar: un tiempo esperado y uno pesimista.",
    icono: <svg {...ICONO}><circle cx="12" cy="13" r="7.5" /><path d="M12 9v4l2.5 2M10 2.5h4" /></svg>,
  },
  {
    titulo: "Aplica reglas",
    texto: "Evita usar una ambulancia medicalizada en una urgencia si hay una básica a tiempo y evita dejar zonas de "
      + "alta demanda sin una ambulancia a menos de 20 minutos, salvo en emergencias 01, donde manda el tiempo.",
    icono: <svg {...ICONO}><path d="M9 6h11M9 12h11M9 18h11M4 6l1 1 1.8-2M4 12l1 1 1.8-2M4 18l1 1 1.8-2" /></svg>,
  },
  {
    titulo: "Sugiere",
    texto: "Propone la móvil, explica por qué y, si conviene, un primer respondiente que llegue antes.",
    icono: <svg {...ICONO}><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>,
  },
];

// ------------------------------------------------------------------ ejemplo (ESC-02, solicitud 4)
function Ejemplo({ r }: { r: RespuestaSugerir }) {
  const rec = r.recomendada;
  const tam: Opcion | undefined = r.opciones.find((o) => o.tipo_movil === "TAM" && !o.recomendada);
  if (!rec) return null;
  const veces = tam ? tam.costo / rec.costo : 0;
  const costo = Math.round(veces) === 2 ? "el doble" : `${fmtNumCorto(veces)} veces más`;
  return (
    <div className="ejemplo">
      <span className="etiqueta">Ejemplo</span>
      <p>
        Emergencia 01 en Popular, jueves 6 p. m.: sugiere la <Movil id={rec.id_movil} tipo={rec.tipo_movil} />, que
        llega en <b className="mono">{fmtNum1(rec.tiempo_esperado_min)} min</b>.
        {tam && <> La TAM llegaba casi igual ({fmtNum1(tam.tiempo_esperado_min)} min) pero costaba {costo}.</>}
      </p>
      <p className="ayuda">Primera emergencia 01 del escenario <span className="id">ESC-02</span>, calculada por el motor.</p>
    </div>
  );
}

// ------------------------------------------------------------------ precisión
function Precision({ m }: { m: Metricas }) {
  const r = m.red;
  const p = m.pesimista;
  const cp = m.conjunto_prueba;
  const modelos = [...m.comparacion_modelos].sort((a, b) => a.mae - b.mae);
  const lineal = m.comparacion_modelos.find((x) => x.modelo === "Regresión lineal");
  const mae01 = r.por_clasificacion.find((x) => x.clasificacion === "01")?.mae;
  return (
    <section className="texto">
      <h2>Qué tan preciso es</h2>
      <ul className="lista-simple">
        <li>
          En promedio se equivoca <b>{fmtNum1(r.mae)} minutos</b>
          {mae01 !== undefined && <>; en emergencias, <b>{fmtNumCorto(mae01)} minutos</b></>}.
        </li>
        <li><b>{Math.round(p.cobertura / 10)} de cada 10 veces</b> la móvil llega antes del tiempo pesimista.</li>
      </ul>
      <p className="ayuda">
        Medido con {cp.viajes.toLocaleString("es-CO")} viajes del {Number(cp.desde.slice(8))} al{" "}
        {Number(cp.hasta.slice(8))} de abril, días que el modelo no vio al entrenarse.
      </p>
      <p>
        Probamos {m.comparacion_modelos.length} modelos; la red neuronal empata con la regresión lineal pero se
        equivoca menos en emergencias.
      </p>

      <details className="detalle-tecnico">
        <summary>Ver detalle técnico</summary>
        <div className="detalle-cuerpo">
          <dl className="cifras">
            <div><dt>Error promedio del tiempo de llegada</dt><dd className="mono">{fmtNum2(r.mae)} min</dd></div>
            <div><dt>Error en emergencias y urgencias</dt>
              <dd className="mono">{fmtNum2(r.mae_01_02)} min{lineal && <span className="tenue"> (regresión lineal: {fmtNum2(lineal.mae_01_02)})</span>}</dd></div>
            <div><dt>Variación de los tiempos que explica (R²)</dt><dd className="mono">{Math.round(r.r2 * 100)} %</dd></div>
            <div><dt>Viajes que llegan antes del tiempo pesimista</dt><dd className="mono">{fmtNum1(p.cobertura)} %</dd></div>
            <div><dt>Viajes con menos de 3 min de error*</dt><dd className="mono">{fmtNum1(r.pct_error_menor_3)} %</dd></div>
          </dl>
          <p className="ayuda">
            * Cálculo de la app sobre el mismo conjunto de prueba; no aparece en el notebook. Las demás cifras salen
            de los archivos que exporta el notebook.
          </p>

          <h3>Comparación de modelos</h3>
          <div className="tabla-marco">
            <table>
              <thead>
                <tr>
                  <th scope="col">Modelo</th>
                  <th scope="col" className="num">Error promedio</th>
                  <th scope="col" className="num">Error en 01 y 02</th>
                  <th scope="col" className="num">9 de cada 10 viajes tienen un error menor a</th>
                  <th scope="col" className="num">R²</th>
                </tr>
              </thead>
              <tbody>
                {modelos.map((x) => (
                  <tr key={x.modelo} className={x.modelo === ELEGIDO ? "fila-sugerida" : undefined}>
                    <th scope="row">{x.modelo}{x.modelo === ELEGIDO && <span className="marca-sugerida">Elegido</span>}</th>
                    <td className="num mono">{fmtNum2(x.mae)} min</td>
                    <td className="num mono">{fmtNum2(x.mae_01_02)} min</td>
                    <td className="num mono">{fmtNum2(x.p90_error)} min</td>
                    <td className="num mono">{fmtNum2(x.r2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3>Datos</h3>
          <p>
            Todos los datos son ficticios y los entregó el reto EstudIA: 10.402 servicios del 16 de marzo al 30 de
            abril de 2026, 26 móviles en 8 bases, 62 zonas con su matriz de tiempos y distancias, y 14 escenarios de
            referencia. Los tiempos objetivo son 15 min para emergencias (01), 20 para urgencias (02), 45 para
            priorizados (07), 90 para consultas (03) y 180 para consultas banales (06).
          </p>
        </div>
      </details>
    </section>
  );
}
