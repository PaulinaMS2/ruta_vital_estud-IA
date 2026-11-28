import { useEffect, useState } from "react";

type Tema = "claro" | "oscuro";

function temaActual(): Tema {
  return document.documentElement.dataset.tema === "oscuro" ? "oscuro" : "claro";
}

/** Alterna entre tema claro y oscuro. La elección se guarda; sin elección guardada se sigue al sistema. */
export function BotonTema() {
  const [tema, setTema] = useState<Tema>(temaActual);

  useEffect(() => { document.documentElement.dataset.tema = tema; }, [tema]);

  // Mientras la persona no haya elegido, acompaña los cambios del sistema.
  useEffect(() => {
    const consulta = window.matchMedia("(prefers-color-scheme: dark)");
    const alCambiar = (e: MediaQueryListEvent) => {
      let guardado: string | null = null;
      try { guardado = localStorage.getItem("tema"); } catch { /* sin almacenamiento */ }
      if (!guardado) setTema(e.matches ? "oscuro" : "claro");
    };
    consulta.addEventListener("change", alCambiar);
    return () => consulta.removeEventListener("change", alCambiar);
  }, []);

  const siguiente: Tema = tema === "oscuro" ? "claro" : "oscuro";
  const alternar = () => {
    setTema(siguiente);
    try { localStorage.setItem("tema", siguiente); } catch { /* sin almacenamiento */ }
  };

  return (
    <button type="button" className="boton-tema" onClick={alternar}
            aria-label={`Cambiar a tema ${siguiente}`} title={`Cambiar a tema ${siguiente}`}>
      {siguiente === "oscuro" ? (
        <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true">
          <path d="M15.5 12.6A6.5 6.5 0 0 1 7.4 4.5a6.5 6.5 0 1 0 8.1 8.1z" fill="currentColor" />
        </svg>
      ) : (
        <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor"
             strokeWidth="1.6" strokeLinecap="round">
          <circle cx="10" cy="10" r="3.4" fill="currentColor" stroke="none" />
          <path d="M10 1.8v2M10 16.2v2M1.8 10h2M16.2 10h2M4.2 4.2l1.4 1.4M14.4 14.4l1.4 1.4M4.2 15.8l1.4-1.4M14.4 5.6l1.4-1.4" />
        </svg>
      )}
      <span className="boton-tema-texto">{siguiente === "oscuro" ? "Oscuro" : "Claro"}</span>
    </button>
  );
}
