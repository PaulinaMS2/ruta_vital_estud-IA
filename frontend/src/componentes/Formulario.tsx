import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import type { Clasificacion, ClasificacionInfo, Escenario, EstadoMovil, SolicitudSugerir, Zona } from "../api/tipos";
import { aInputFecha } from "../formato";

interface Props {
  zonas: Zona[];
  escenarios: Escenario[];
  clasificaciones: ClasificacionInfo[];
  cargando: boolean;
  onEnviar: (s: SolicitudSugerir) => void;
}

const PLURAL: Record<EstadoMovil, [string, string]> = {
  DISPONIBLE: ["disponible", "disponibles"],
  RETORNANDO: ["retornando", "retornando"],
  EN_ATENCION: ["en atención", "en atención"],
  EN_TRASLADO: ["en traslado", "en traslado"],
  FUERA_SERVICIO: ["fuera de servicio", "fuera de servicio"],
};

function resumenFlota(e: Escenario): string {
  const partes = (Object.keys(PLURAL) as EstadoMovil[])
    .filter((s) => e.resumen[s])
    .map((s) => `${e.resumen[s]} ${PLURAL[s][e.resumen[s] === 1 ? 0 : 1]}`);
  return partes.join(", ") + ".";
}

export function Formulario({ zonas, escenarios, clasificaciones, cargando, onEnviar }: Props) {
  const inicial = escenarios.find((e) => e.id_escenario === "ESC-02") ?? escenarios[0];
  const [idEscenario, setIdEscenario] = useState(inicial?.id_escenario ?? "");
  const [zona, setZona] = useState(inicial?.primera_solicitud.zona_paciente ?? "");
  const [clasificacion, setClasificacion] = useState<Clasificacion>(inicial?.primera_solicitud.clasificacion ?? "01");
  const [fecha, setFecha] = useState(inicial ? aInputFecha(inicial.primera_solicitud.fecha_hora) : "");

  const escenario = escenarios.find((e) => e.id_escenario === idEscenario);
  const porMunicipio = useMemo(() => {
    const grupos = new Map<string, Zona[]>();
    for (const z of zonas) grupos.set(z.municipio, [...(grupos.get(z.municipio) ?? []), z]);
    return [...grupos.entries()];
  }, [zonas]);

  function cambiarEscenario(id: string) {
    setIdEscenario(id);
    const e = escenarios.find((x) => x.id_escenario === id);
    if (e) {
      setZona(e.primera_solicitud.zona_paciente);
      setClasificacion(e.primera_solicitud.clasificacion);
      setFecha(aInputFecha(e.primera_solicitud.fecha_hora));
    }
  }

  // Al abrir, resuelve el caso de ejemplo para que la pantalla muestre de inmediato lo que hace la herramienta
  const yaEnviado = useRef(false);
  useEffect(() => {
    if (yaEnviado.current || !inicial) return;
    yaEnviado.current = true;
    onEnviar({ zona_paciente: zona, clasificacion, fecha_hora: `${fecha}:00`, id_escenario: idEscenario });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  function enviar(ev: FormEvent) {
    ev.preventDefault();
    onEnviar({ zona_paciente: zona, clasificacion, fecha_hora: `${fecha}:00`, id_escenario: idEscenario });
  }

  return (
    <form className="formulario" onSubmit={enviar}>
      <div className="campo">
        <label htmlFor="zona">Zona del paciente</label>
        <select id="zona" value={zona} onChange={(e) => setZona(e.target.value)} required>
          {porMunicipio.map(([municipio, lista]) => (
            <optgroup key={municipio} label={municipio}>
              {lista.map((z) => (
                <option key={z.id_zona} value={z.id_zona}>
                  {z.comuna.replace(/^\d+\s*-\s*/, "")} ({z.id_zona})
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      </div>

      <fieldset className="campo">
        <legend>Clasificación</legend>
        <div className="lista-clasif">
          {clasificaciones.map((c) => (
            <label key={c.codigo} className="opcion-clasif">
              <input type="radio" name="clasificacion" value={c.codigo} checked={clasificacion === c.codigo}
                     onChange={() => setClasificacion(c.codigo)} />
              <span className={`codigo-color m-${c.codigo}`} aria-hidden="true" />
              <span className="id">{c.codigo}</span>
              <span>{c.nombre}</span>
              <span className="tenue mono">{c.objetivo_min} min</span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="campo">
        <label htmlFor="fecha">Fecha y hora</label>
        <input id="fecha" type="datetime-local" value={fecha} onChange={(e) => setFecha(e.target.value)} required />
      </div>

      <div className="campo">
        <label htmlFor="escenario">Estado de la flota</label>
        <select id="escenario" value={idEscenario} onChange={(e) => cambiarEscenario(e.target.value)} required>
          {escenarios.map((e) => (
            <option key={e.id_escenario} value={e.id_escenario}>{e.id_escenario} · {e.nombre}</option>
          ))}
        </select>
        {escenario && <p className="ayuda">{escenario.descripcion} {resumenFlota(escenario)}</p>}
        <p className="ayuda">Al cambiar el escenario se cargan su zona, clasificación y hora de ejemplo.</p>
      </div>

      <button type="submit" className="boton boton-primario" disabled={cargando}>
        {cargando ? "Calculando…" : "Sugerir móvil"}
      </button>
    </form>
  );
}
