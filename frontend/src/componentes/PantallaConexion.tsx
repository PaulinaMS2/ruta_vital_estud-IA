import type { EstadoConexion } from "../useConexion";
import { API_URL } from "../api/cliente";

interface Props {
  estado: Exclude<EstadoConexion, { fase: "lista" }>;
  onReintentar: () => void;
}

export function PantallaConexion({ estado, onReintentar }: Props) {
  if (estado.fase === "error") {
    return (
      <section className="conexion" role="alert">
        <h1>No fue posible conectar con el servidor</h1>
        <p>{estado.mensaje}</p>
        {API_URL && <p className="tenue">Servidor configurado: <span className="id">{API_URL}</span></p>}
        <button type="button" className="boton boton-primario" onClick={onReintentar}>Reintentar</button>
      </section>
    );
  }
  const lento = estado.segundos >= 5;
  return (
    <section className="conexion" aria-live="polite" aria-busy="true">
      <span className="girador" aria-hidden="true" />
      <h1>Conectando con el servidor</h1>
      {lento ? (
        <>
          <p>
            El servidor gratuito se apaga cuando nadie lo usa. La primera conexión puede tardar cerca de un minuto
            mientras se enciende; después responde en segundos.
          </p>
          <p className="tenue mono">{estado.segundos} s</p>
        </>
      ) : (
        <p className="tenue">Un momento.</p>
      )}
    </section>
  );
}
