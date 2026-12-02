import { ITENS, Svg } from "./Sidebar.jsx";

// Navegação do celular/tablet: barra inferior de vidro, no lugar da barra lateral.
export default function NavInferior({ ativo, onChange }) {
  return (
    <nav className="lg:hidden fixed bottom-0 inset-x-0 z-40 px-2 pb-[max(.5rem,env(safe-area-inset-bottom))] pt-2
                    border-t border-borda backdrop-blur-xl"
         style={{ background: "linear-gradient(0deg, rgba(10,12,16,.96), rgba(17,20,26,.88))" }}>
      <div className="flex gap-1 overflow-x-auto sem-barra">
        {ITENS.map((it) => {
          const sel = ativo === it.id;
          return (
            <button key={it.id} onClick={() => onChange(it.id)}
                    className={`relative flex-1 min-w-[50px] flex flex-col items-center gap-1 py-1.5 px-0.5 rounded-xl text-[9.5px] transition
                      ${sel ? "text-white bg-azul shadow-brilho-azul" : "text-white/60 active:bg-white/10"}`}>
              <Svg>{it.icone}</Svg>
              <span className="leading-none truncate max-w-full">{it.rotulo}</span>
            </button>
          );
        })}
      </div>
    </nav>
  );
}
