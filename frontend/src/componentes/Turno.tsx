import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api/cliente";
import type { Escenario, Movil as MovilApi, ParametrosTurno, Zona } from "../api/tipos";
import { fmtMin, fmtNum1, fmtPesosCortos } from "../formato";
import { MotorTurno, OBJETIVO, type Instantanea, type MovilTurno, type SolicitudTurno } from "../turno/motorTurno";
import { Cargando, Codigo, Estado, MensajeError, Movil } from "./comunes";
import { nombreZona } from "./Resultado";

const VELOCIDADES = [
  { id: "lenta", nombre: "Despacio: 1 hora del turno en 2 minutos", ms: 2000 },
  { id: "normal", nombre: "Normal: 1 hora del turno en 1 minuto", ms: 1000 },
  { id: "rapida", nombre: "Rápido: 1 hora del turno en 18 segundos", ms: 300 },
];
const RITMOS = [
  { valor: 1, nombre: "Normal, como en los datos del reto" },
  { valor: 1.5, nombre: "Día ocupado: 50 % más llamadas" },
  { valor: 2, nombre: "Día crítico: el doble de llamadas" },
];

interface Props {
  zonas: Zona[];
  escenarios: Escenario[];
}

export function Turno({ zonas, escenarios }: Props) {
  const [param, setParam] = useState<ParametrosTurno | null>(null);
  const [moviles, setMoviles] = useState<MovilApi[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.turnoParametros(), api.moviles()])
      .then(([p, m]) => { setParam(p); setMoviles(m); })
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <div className="vista">
      <header className="vista-cabeza">
        <h1>Turno en vivo</h1>
        <p>
          Las solicitudes llegan solas, con la frecuencia, las clasificaciones, las zonas y los motivos del histórico.
          Ruta Vital resuelve cada una con la flota de ese minuto y la móvil asignada queda ocupada.
        </p>
      </header>
      {error ? <MensajeError titulo="No se pudo preparar el turno" texto={error} />
        : !param || !moviles ? <Cargando texto="Preparando el turno…" />
        : <TurnoListo param={param} moviles={moviles} zonas={zonas} escenarios={escenarios} />}
    </div>
  );
}

function TurnoListo({ param, moviles, zonas, escenarios }: Props & { param: ParametrosTurno; moviles: MovilApi[] }) {
  const [idEscenario, setIdEscenario] = useState("ESC-02");
  const [velocidad, setVelocidad] = useState("normal");
  const [ritmo, setRitmo] = useState(1);
  const [corriendo, setCorriendo] = useState(false);
  const [snap, setSnap] = useState<Instantanea | null>(null);
  const [escenario, setEscenario] = useState<Escenario | null>(null);
  const motor = useRef<MotorTurno | null>(null);

  function reiniciar(id = idEscenario) {
    setCorriendo(false);
    const e = id === "azar" ? escenarios[Math.floor(Math.random() * escenarios.length)]
      : escenarios.find((x) => x.id_escenario === id)!;
    setEscenario(e);
    motor.current = new MotorTurno(param, e, moviles, setSnap);
  }

  useEffect(() => { reiniciar(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Un tic por minuto del turno. Si el servidor tarda en responder, el reloj espera.
  useEffect(() => {
    if (!corriendo) return;
    let vivo = true;
    let temporizador: number | undefined;
    const ms = VELOCIDADES.find((v) => v.id === velocidad)!.ms;
    const tic = async () => {
      const t0 = Date.now();
      await motor.current?.avanzar(ritmo);
      if (vivo) temporizador = window.setTimeout(tic, Math.max(0, ms - (Date.now() - t0)));
    };
    temporizador = window.setTimeout(tic, ms);
    return () => { vivo = false; window.clearTimeout(temporizador); };
  }, [corriendo, velocidad, ritmo]);

  if (!snap) return null;
  const minuto = Math.round((snap.reloj - snap.inicio) / 60000);

  return (
    <>
      <section className="consola">
        <div className="reloj">
          <span className="reloj-hora mono">{hora(snap.reloj)}</span>
          <span className="tenue">{dia(snap.reloj)} · minuto {minuto} del turno</span>
        </div>
        <p className="consola-explicacion">
          {minuto === 0 && !corriendo
            ? <>Al iniciar, el reloj avanza y las llamadas empiezan a llegar solas. La situación de partida es{" "}
                <b>{escenario?.nombre.toLowerCase()}</b>.</>
            : corriendo ? <>El turno está corriendo. Situación de partida: {escenario?.nombre.toLowerCase()}.</>
            : <>Turno en pausa. Presione "Continuar" para seguir.</>}
        </p>
        <div className="consola-acciones">
          <button type="button" className="boton boton-primario" onClick={() => setCorriendo(!corriendo)}>
            {corriendo ? "Pausar" : minuto === 0 ? "Iniciar turno" : "Continuar"}
          </button>
          <button type="button" className="boton" disabled={snap.ocupado}
                  onClick={() => void motor.current?.llegaAhora()}>
            Simular una llamada ahora
          </button>
          <button type="button" className="boton boton-texto" onClick={() => reiniciar()}>Reiniciar</button>
        </div>
      </section>

      <details className="ajustes">
        <summary>Cambiar condiciones de la simulación</summary>
        <div className="ajustes-campos">
          <div className="campo">
            <label htmlFor="t-flota">¿Cómo está la flota al empezar?</label>
            <select id="t-flota" value={idEscenario} disabled={corriendo}
                    onChange={(e) => { setIdEscenario(e.target.value); reiniciar(e.target.value); }}>
              <option value="azar">Una situación al azar</option>
              {escenarios.map((e) => <option key={e.id_escenario} value={e.id_escenario}>{e.nombre} ({e.id_escenario})</option>)}
            </select>
            <p className="ayuda">
              Una de las 14 situaciones del reto: qué ambulancias están libres, ocupadas o en mantenimiento, y a qué
              hora empieza el turno.{corriendo && " Pause el turno para cambiarla."}
            </p>
          </div>
          <div className="campo">
            <label htmlFor="t-vel">¿Qué tan rápido pasa el tiempo?</label>
            <select id="t-vel" value={velocidad} onChange={(e) => setVelocidad(e.target.value)}>
              {VELOCIDADES.map((v) => <option key={v.id} value={v.id}>{v.nombre}</option>)}
            </select>
            <p className="ayuda">El turno se acelera para verlo en pocos minutos.</p>
          </div>
          <div className="campo">
            <label htmlFor="t-ritmo">¿Cuántas llamadas entran?</label>
            <select id="t-ritmo" value={ritmo} onChange={(e) => setRitmo(Number(e.target.value))}>
              {RITMOS.map((r) => <option key={r.valor} value={r.valor}>{r.nombre}</option>)}
            </select>
            <p className="ayuda">
              Normal son unas 15 llamadas por hora en la tarde. Con más llamadas se ve qué pasa cuando las
              ambulancias no alcanzan.
            </p>
          </div>
        </div>
      </details>

      <p className="nota-simulacion">
        Simulación con solicitudes generadas al azar; la sugerencia se acepta automáticamente. No son resultados de
        evaluación.
      </p>

      <Resumen snap={snap} />

      <div className="tablero">
        <section className="bloque">
          <h3>Solicitudes</h3>
          {snap.solicitudes.length === 0 ? (
            <p className="tenue">
              {corriendo ? "Esperando la primera llamada…" : 'Presione "Iniciar turno" para que empiecen a llegar las llamadas.'}
            </p>
          ) : (
            <div className="tabla-marco tabla-alta">
              <table className="tabla-solicitudes">
                <thead>
                  <tr>
                    <th scope="col">Hora</th>
                    <th scope="col">Solicitud</th>
                    <th scope="col">Asignada</th>
                    <th scope="col" className="num">Primera llegada</th>
                    <th scope="col">Resultado</th>
                  </tr>
                </thead>
                <tbody>
                  {snap.solicitudes.slice(0, 60).map((s) => (
                    <FilaSolicitud key={s.id} s={s} zonas={zonas} reloj={snap.reloj} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        <Flota flota={snap.flota} zonas={zonas} reloj={snap.reloj} />
      </div>
    </>
  );
}

// ------------------------------------------------------------------ piezas
const hora = (ms: number) => new Date(ms).toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit", hour12: false });
const dia = (ms: number) => new Date(ms).toLocaleDateString("es-CO", { weekday: "long", day: "numeric", month: "long" });

function Resumen({ snap }: { snap: Instantanea }) {
  const r = useMemo(() => {
    const asignadas = snap.solicitudes.filter((s) => s.estado === "asignada");
    const aTiempo = asignadas.filter((s) => s.a_tiempo).length;
    const libres = snap.flota.filter((m) => m.estado === "DISPONIBLE" || m.estado === "RETORNANDO").length;
    const operativas = snap.flota.filter((m) => m.estado !== "FUERA_SERVICIO").length;
    const prom = asignadas.length ? asignadas.reduce((x, s) => x + (s.primera_llegada_min ?? 0), 0) / asignadas.length : null;
    const costo = asignadas.reduce((x, s) => x + (s.recomendada?.costo ?? 0) + (s.primer_respondiente?.costo ?? 0), 0);
    const cola = snap.solicitudes.filter((s) => s.estado === "en_cola").length;
    return { asignadas: asignadas.length, aTiempo, libres, operativas, prom, costo, cola };
  }, [snap]);
  const pct = r.asignadas ? Math.round((100 * r.aTiempo) / r.asignadas) : null;
  return (
    <dl className="resumen">
      <div className="resumen-principal">
        <dt>Llegan a tiempo</dt>
        <dd><span className="mono">{pct === null ? "—" : `${pct} %`}</span>
          <span className="tenue"> {r.aTiempo} de {r.asignadas} asignadas</span></dd>
      </div>
      <div><dt>Recibidas</dt><dd className="mono">{snap.solicitudes.length}</dd></div>
      <div><dt>En cola</dt><dd className={`mono${r.cola ? " texto-alerta" : ""}`}>{r.cola}</dd></div>
      <div><dt>Primera llegada promedio</dt><dd className="mono">{r.prom === null ? "—" : fmtMin(r.prom)}</dd></div>
      <div><dt>Móviles libres</dt><dd className="mono">{r.libres} de {r.operativas}</dd></div>
      <div><dt>Costo estimado</dt><dd className="mono">{fmtPesosCortos(r.costo)}</dd></div>
    </dl>
  );
}

function FilaSolicitud({ s, zonas, reloj }: { s: SolicitudTurno; zonas: Zona[]; reloj: number }) {
  const rec = s.recomendada;
  const nueva = reloj - s.llegada < 2 * 60000;
  return (
    <tr className={nueva ? "fila-nueva" : undefined}>
      <td className="mono">{hora(s.llegada)}</td>
      <td>
        <div className="sol-linea"><Codigo codigo={s.clasificacion} /> <b>{nombreZona(zonas, s.zona)}</b></div>
        <div className="tenue">{s.motivo}{s.discriminador && `, ${s.discriminador.toLowerCase()}`}</div>
      </td>
      <td>
        {s.estado === "asignada" && rec ? (
          <>
            <Movil id={rec.id_movil} tipo={rec.tipo_movil} />
            {s.primer_respondiente && (
              <div className="tenue">+ <span className="id">{s.primer_respondiente.id_movil}</span> VMD primer respondiente</div>
            )}
          </>
        ) : s.estado === "procesando" ? <span className="tenue">Buscando móvil…</span>
          : s.estado === "en_cola" ? <span className="tenue">Sin móvil compatible libre</span>
          : <span className="tenue">Error de conexión, se reintenta</span>}
      </td>
      <td className="num mono">
        {s.primera_llegada_min !== null ? fmtMin(s.primera_llegada_min) : "—"}
        <div className="tenue">de {OBJETIVO[s.clasificacion]} min</div>
      </td>
      <td>
        {s.estado === "asignada"
          ? <Estado tono={s.a_tiempo ? "bien" : "mal"}>{s.a_tiempo ? "A tiempo" : "Tarde"}</Estado>
          : s.estado === "en_cola"
            ? <Estado tono="alerta">En cola {fmtNum1((reloj - s.llegada) / 60000)} min</Estado>
            : <Estado tono="neutro">Pendiente</Estado>}
        {s.espera_cola_min > 0 && s.estado === "asignada" && (
          <div className="tenue">esperó {fmtNum1(s.espera_cola_min)} min en cola</div>
        )}
      </td>
    </tr>
  );
}

function Flota({ flota, zonas, reloj }: { flota: MovilTurno[]; zonas: Zona[]; reloj: number }) {
  const libres = flota.filter((m) => m.estado === "DISPONIBLE" || m.estado === "RETORNANDO");
  const ocupadas = flota.filter((m) => m.estado === "EN_ATENCION" || m.estado === "EN_TRASLADO")
    .sort((a, b) => (a.libera_en ?? 0) - (b.libera_en ?? 0));
  const fuera = flota.filter((m) => m.estado === "FUERA_SERVICIO");
  const orden = (a: MovilTurno, b: MovilTurno) => a.id_movil.localeCompare(b.id_movil);
  return (
    <section className="bloque flota">
      <h3>Flota</h3>
      <GrupoFlota titulo="Libres" lista={[...libres].sort(orden)} zonas={zonas}
                  detalle={(m) => m.estado === "RETORNANDO" ? "regresando a base" : m.zona === m.zona_base ? "en base" : "libre"} />
      <GrupoFlota titulo="Ocupadas" lista={ocupadas} zonas={zonas}
                  detalle={(m) => m.libera_en ? `libre en ${Math.max(0, Math.round((m.libera_en - reloj) / 60000))} min` : "ocupada"} />
      {fuera.length > 0 && (
        <GrupoFlota titulo="Fuera de servicio" lista={fuera.sort(orden)} zonas={zonas} detalle={() => "mantenimiento"} />
      )}
    </section>
  );
}

function GrupoFlota({ titulo, lista, zonas, detalle }: {
  titulo: string; lista: MovilTurno[]; zonas: Zona[]; detalle: (m: MovilTurno) => string;
}) {
  return (
    <div className="grupo-flota">
      <h4>{titulo} <span className="tenue mono">{lista.length}</span></h4>
      {lista.length === 0 ? <p className="tenue">Ninguna.</p> : (
        <ul>
          {lista.map((m) => (
            <li key={m.id_movil}>
              <Movil id={m.id_movil} tipo={m.tipo_movil} />
              <span className="grupo-flota-detalle">
                <span>{detalle(m)}{m.atendiendo ? ` · ${m.atendiendo}` : ""}</span>
                <span className="tenue">{nombreZona(zonas, m.zona)}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
