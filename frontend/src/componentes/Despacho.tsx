import { useRef, useState } from "react";
import { api } from "../api/cliente";
import type { ClasificacionInfo, Escenario, RespuestaSugerir, SolicitudSugerir, Zona } from "../api/tipos";
import { Cargando, MensajeError } from "./comunes";
import { Formulario } from "./Formulario";
import { Resultado } from "./Resultado";

interface Props {
  zonas: Zona[];
  escenarios: Escenario[];
  clasificaciones: ClasificacionInfo[];
}

export function Despacho(props: Props) {
  const [respuesta, setRespuesta] = useState<RespuestaSugerir | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(false);
  const [lento, setLento] = useState(false);
  const reloj = useRef<number | undefined>(undefined);

  async function sugerir(s: SolicitudSugerir) {
    setCargando(true);
    setError(null);
    setLento(false);
    reloj.current = window.setTimeout(() => setLento(true), 5000);
    try {
      setRespuesta(await api.sugerir(s));
    } catch (e) {
      setRespuesta(null);
      setError(e instanceof Error ? e.message : "Ocurrió un error inesperado.");
    } finally {
      window.clearTimeout(reloj.current);
      setCargando(false);
    }
  }

  return (
    <div className="vista">
      <header className="vista-cabeza">
        <h1>Nueva solicitud</h1>
        <p>Ingrese la zona, la clasificación y la hora. Ruta Vital estima cuánto tarda cada móvil en llegar y sugiere cuál enviar.</p>
      </header>
      <div className="despacho">
        <Formulario {...props} cargando={cargando} onEnviar={sugerir} />
        <div className="despacho-resultado">
          {cargando && <Cargando texto="Calculando el tiempo de llegada de cada móvil…" lento={lento} />}
          {error && !cargando && <MensajeError titulo="No se pudo calcular la sugerencia" texto={error} />}
          {respuesta && !cargando && <Resultado respuesta={respuesta} zonas={props.zonas} />}
          {!respuesta && !error && !cargando && (
            <div className="vacio">
              <p><b>La sugerencia aparecerá aquí.</b></p>
              <p className="tenue">
                El formulario ya trae un caso de ejemplo del escenario ESC-02 (hora pico de la tarde). Presione
                "Sugerir móvil" para verlo.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
