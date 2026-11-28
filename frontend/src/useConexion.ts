import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api/cliente";

export type EstadoConexion =
  | { fase: "conectando"; segundos: number }
  | { fase: "lista" }
  | { fase: "error"; mensaje: string };

const ESPERA_MAXIMA_S = 120;   // Render gratis puede tardar cerca de un minuto en despertar

/** Llama a /health al abrir la app y reintenta mientras el servidor despierta. */
export function useConexion() {
  const [estado, setEstado] = useState<EstadoConexion>({ fase: "conectando", segundos: 0 });
  const intento = useRef(0);

  const conectar = useCallback(async () => {
    const id = ++intento.current;
    const inicio = Date.now();
    setEstado({ fase: "conectando", segundos: 0 });
    const reloj = setInterval(() => {
      if (id === intento.current) {
        setEstado({ fase: "conectando", segundos: Math.round((Date.now() - inicio) / 1000) });
      }
    }, 1000);
    let ultimoError = "No se pudo conectar con el servidor.";
    try {
      while ((Date.now() - inicio) / 1000 < ESPERA_MAXIMA_S) {
        try {
          await api.salud(30_000);
          if (id === intento.current) setEstado({ fase: "lista" });
          return;
        } catch (e) {
          ultimoError = e instanceof Error ? e.message : ultimoError;
          if (ultimoError.startsWith("Falta configurar")) break;
          await new Promise((r) => setTimeout(r, 3000));
        }
        if (id !== intento.current) return;
      }
      if (id === intento.current) setEstado({ fase: "error", mensaje: ultimoError });
    } finally {
      clearInterval(reloj);
    }
  }, []);

  useEffect(() => {
    void conectar();
  }, [conectar]);

  return { estado, reintentar: conectar };
}
