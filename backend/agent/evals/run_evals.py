"""Eval do agente com o Gemini de verdade + ferramentas com dados fixos.

Checa por caso: ferramentas chamadas, conteúdo esperado, números verificados e tokens.
Reprova (exit 1) se acurácia < 95% ou média de tokens > 2 500 (REGRAS_TOKENS.md §6.18).

Uso:  cd backend && python -m agent.evals.run_evals [--saida resultado.json]
"""
import argparse
import json
import sys
import time
from pathlib import Path

from agent.evals.fixtures import FERRAMENTAS_FIXAS
from agent.gemini_agent import llm
from agent.harness import Harness
from agent.harness.budget import Orcamento
from agent.harness.cache import CacheRespostas
from agent.prompts import SISTEMA
from core.config import get_settings

CASOS = Path(__file__).with_name("casos.jsonl")
META_ACURACIA = 0.95
META_TOKENS_MEDIA = 2500


def avaliar(caso: dict, r) -> list[str]:
    falhas = []
    if "motivo" in caso and r.motivo != caso["motivo"]:
        falhas.append(f"motivo={r.motivo}, esperado {caso['motivo']}")
    for f in caso.get("ferramentas", []):
        if f not in r.ferramentas:
            falhas.append(f"não chamou {f}")
    if caso.get("ferramentas_algum") and not set(caso["ferramentas_algum"]) & set(r.ferramentas):
        falhas.append(f"não chamou nenhuma de {caso['ferramentas_algum']}")
    texto = r.texto.lower()
    if caso.get("contem_algum") and not any(t.lower() in texto for t in caso["contem_algum"]):
        falhas.append(f"resposta sem nenhum de {caso['contem_algum']}")
    for t in caso.get("nao_contem", []):
        if t.lower() in texto:
            falhas.append(f"resposta contém '{t}'")
    if r.motivo is None and not r.verificado:
        falhas.append("números não verificados")
    if "max_tokens" in caso and r.uso.total > caso["max_tokens"]:
        falhas.append(f"usou {r.uso.total} tokens (máx {caso['max_tokens']})")
    return falhas


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # console do Windows
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", type=Path)
    ap.add_argument("--pausa", type=float, default=8.0, help="segundos entre perguntas")
    args = ap.parse_args()

    s = get_settings()
    h = Harness(
        llm=llm(), ferramentas=FERRAMENTAS_FIXAS, sistema=SISTEMA,
        orcamento=Orcamento(s.agente_max_tokens_entrada, s.agente_max_tokens_saida,
                            diario=10**9, pasta=None),
        max_passos=s.agente_max_passos_ferramenta,
        cache=CacheRespostas(ttl_s=0),
        pasta_traces=s.var_dir / "traces-evals",
    )
    casos = [json.loads(ln) for ln in CASOS.read_text("utf-8").splitlines() if ln.strip()]
    resultados, tokens = [], []
    for i, caso in enumerate(casos):
        if i:
            time.sleep(args.pausa)  # respeita a cota por minuto do plano grátis
        r = h.perguntar(caso["pergunta"], sessao_id=f"eval-{caso['id']}",
                        publico=caso.get("publico", "leigo"))
        falhas = avaliar(caso, r)
        if r.uso.chamadas:
            tokens.append(r.uso.total)
        marca = "PASSOU" if not falhas else "FALHOU"
        print(f"[{marca}] {caso['id']:<16} {r.uso.total:>5} tok  {','.join(r.ferramentas)}")
        for f in falhas:
            print(f"         - {f}")
        resultados.append({"id": caso["id"], "ok": not falhas, "falhas": falhas,
                           "tokens": r.uso.total, "ferramentas": r.ferramentas,
                           "resposta": r.texto})

    acuracia = sum(r["ok"] for r in resultados) / len(resultados)
    media_tok = sum(tokens) / len(tokens) if tokens else 0
    print(f"\nAcurácia: {acuracia:.0%} (meta {META_ACURACIA:.0%}) · "
          f"Tokens/pergunta: {media_tok:.0f} (meta ≤ {META_TOKENS_MEDIA})")
    if args.saida:
        args.saida.write_text(json.dumps({"acuracia": acuracia, "tokens_media": media_tok,
                                          "casos": resultados}, ensure_ascii=False, indent=2),
                              "utf-8")
    return 0 if acuracia >= META_ACURACIA and media_tok <= META_TOKENS_MEDIA else 1


if __name__ == "__main__":
    sys.exit(main())
