import { useEffect, useRef, useState } from "react";

// Número que "conta" até o valor novo (easeOutCubic).
export function useContador(alvo, duracao = 900) {
  const [valor, setValor] = useState(alvo ?? null);
  const anterior = useRef(alvo ?? 0);
  useEffect(() => {
    if (alvo == null || Number.isNaN(alvo)) { setValor(null); return; }
    const de = anterior.current ?? 0;
    const inicio = performance.now();
    let raf;
    const passo = (t) => {
      const p = Math.min(1, (t - inicio) / duracao);
      const e = 1 - Math.pow(1 - p, 3);
      setValor(de + (alvo - de) * e);
      if (p < 1) raf = requestAnimationFrame(passo);
      else anterior.current = alvo;
    };
    raf = requestAnimationFrame(passo);
    return () => cancelAnimationFrame(raf);
  }, [alvo, duracao]);
  return valor;
}

// Carrega dados de uma função assíncrona; recarrega quando `deps` mudam.
export function useDados(fn, deps) {
  const [estado, setEstado] = useState({ dados: null, carregando: true, erro: null });
  useEffect(() => {
    let vivo = true;
    setEstado((e) => ({ ...e, carregando: true, erro: null }));
    fn().then((dados) => vivo && setEstado({ dados, carregando: false, erro: null }))
        .catch((erro) => vivo && setEstado((e) => ({ ...e, carregando: false, erro: erro.message })));
    return () => { vivo = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return estado;
}

// Relógio que atualiza a cada minuto.
export function useAgora(intervalo = 30000) {
  const [agora, setAgora] = useState(new Date());
  useEffect(() => {
    const id = setInterval(() => setAgora(new Date()), intervalo);
    return () => clearInterval(id);
  }, [intervalo]);
  return agora;
}
