"""Adaptador do Gemini (SDK google-genai) com function calling MANUAL e cadeia de modelos.

O loop automático do SDK é desligado: o harness precisa ver cada chamada de função
para validar argumentos, compactar o resultado, contar passos e medir tokens.

Cadeia de modelos + disjuntor (circuit breaker):
    GEMINI_MODEL → GEMINI_MODELOS_RESERVA (ex.: 3.8-flash → 3.5-flash-lite → 3.1-flash-lite)
    Se um modelo estoura a cota DIÁRIA (429 com retryDelay longo), ele fica bloqueado até o
    reset e a mesma chamada segue no próximo — sem esperar horas e sem tentar de novo à toa.

Mensagens neutras usadas pelo runner:
    {"papel": "user",       "texto": str}
    {"papel": "modelo",     "texto": str}            # histórico
    {"papel": "modelo",     "bruto": types.Content}  # resposta original (thought signatures)
    {"papel": "ferramenta", "respostas": [(nome, dict), ...]}
"""
import re
import threading
import time
from typing import Protocol

from agent.harness.budget import OrcamentoExcedido
from agent.harness.retry import com_retry
from agent.harness.tipos import ChamadaFuncao, Ferramenta, RespostaLLM, Uso

_DELAY = re.compile(r"retryDelay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s")
NIVEIS_THINKING = ["minimal", "low", ""]  # do mais barato ao padrão do modelo


class CotaEsgotada(OrcamentoExcedido):
    """Todos os modelos da cadeia estão sem cota agora."""


class LLM(Protocol):
    def gerar(self, *, sistema: str, mensagens: list[dict], ferramentas: list[Ferramenta],
              max_saida: int, nivel: str = "forte") -> RespostaLLM: ...


def _cota_longa(erro: Exception) -> float | None:
    """Segundos até liberar, se o erro for de cota que não volta em instantes."""
    s = str(erro)
    if "RESOURCE_EXHAUSTED" not in s and getattr(erro, "code", None) != 429:
        return None
    m = _DELAY.search(s)
    espera = float(m.group(1)) if m else 60.0
    return espera if (espera > 60 or "per day" in s.lower()) else None


class GeminiLLM:
    def __init__(self, api_key: str, modelos: list[str], thinking_level: str = "low",
                 temperatura: float = 0.2):
        from google import genai

        if not api_key:
            raise RuntimeError("GEMINI_API_KEY não configurada no .env")
        self.client = genai.Client(api_key=api_key)
        self.modelos = [m for m in modelos if m]
        self.temperatura = temperatura
        self._thinking = {m: thinking_level.strip().lower() for m in self.modelos}
        self._bloqueado_ate: dict[str, float] = {}
        self._lock = threading.Lock()

    # ---------- estado da cadeia ----------
    def disponiveis(self) -> list[str]:
        agora = time.time()
        with self._lock:
            return [m for m in self.modelos if self._bloqueado_ate.get(m, 0) <= agora]

    def status(self) -> list[dict]:
        agora = time.time()
        return [{"modelo": m, "thinking": self._thinking[m] or "padrão",
                 "bloqueado_por_s": max(0, round(self._bloqueado_ate.get(m, 0) - agora))}
                for m in self.modelos]

    def _bloquear(self, modelo: str, segundos: float) -> None:
        with self._lock:
            self._bloqueado_ate[modelo] = time.time() + segundos

    # ---------- conversão ----------
    @staticmethod
    def _conteudos(mensagens: list[dict]):
        from google.genai import types

        saida = []
        for m in mensagens:
            if m["papel"] == "user":
                saida.append(types.Content(role="user", parts=[types.Part.from_text(text=m["texto"])]))
            elif m["papel"] == "modelo" and m.get("bruto") is not None:
                saida.append(m["bruto"])
            elif m["papel"] == "modelo":
                saida.append(types.Content(role="model", parts=[types.Part.from_text(text=m["texto"])]))
            elif m["papel"] == "ferramenta":
                saida.append(types.Content(role="user", parts=[
                    types.Part.from_function_response(name=nome, response={"r": resp})
                    for nome, resp in m["respostas"]
                ]))
        return saida

    @staticmethod
    def _thinking_config(nivel: str):
        from google.genai import types

        if not nivel:
            return None
        if nivel.isdigit():  # modelos 2.5 usam orçamento numérico
            return types.ThinkingConfig(thinking_budget=int(nivel))
        return types.ThinkingConfig(thinking_level=nivel)

    # ---------- chamada ----------
    def _chamar(self, modelo: str, sistema: str, mensagens: list[dict],
                ferramentas: list[Ferramenta], max_saida: int):
        from google.genai import types

        tools = None
        if ferramentas:
            tools = [types.Tool(function_declarations=[
                types.FunctionDeclaration(name=f.nome, description=f.descricao, parameters=f.schema())
                for f in ferramentas
            ])]
        while True:
            config = types.GenerateContentConfig(
                system_instruction=sistema,
                temperature=self.temperatura,
                max_output_tokens=max_saida,
                tools=tools,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                thinking_config=self._thinking_config(self._thinking[modelo]),
            )
            try:
                return com_retry(lambda c=config: self.client.models.generate_content(
                    model=modelo, contents=self._conteudos(mensagens), config=c))
            except Exception as erro:  # noqa: BLE001
                # nível de raciocínio não aceito → desce para o próximo e memoriza por modelo
                atual = self._thinking[modelo]
                if "thinking" in str(erro).lower() and atual in NIVEIS_THINKING[:-1]:
                    self._thinking[modelo] = NIVEIS_THINKING[NIVEIS_THINKING.index(atual) + 1]
                    continue
                raise

    def ordem(self, nivel: str = "forte") -> list[str]:
        """'forte' = ordem configurada; 'leve' = modelos lite primeiro (poupa a cota do forte)."""
        disp = self.disponiveis()
        if nivel == "leve":
            return [m for m in disp if "lite" in m] + [m for m in disp if "lite" not in m]
        return disp

    def gerar(self, *, sistema: str, mensagens: list[dict], ferramentas: list[Ferramenta],
              max_saida: int, nivel: str = "forte") -> RespostaLLM:
        ultimo_erro: Exception | None = None
        for modelo in self.ordem(nivel):
            try:
                resp = self._chamar(modelo, sistema, mensagens, ferramentas, max_saida)
            except Exception as erro:  # noqa: BLE001
                espera = _cota_longa(erro)
                if espera is None:
                    raise
                self._bloquear(modelo, espera)
                ultimo_erro = erro
                continue
            return self._converter(resp, modelo)
        raise CotaEsgotada(f"sem cota em nenhum modelo ({ultimo_erro or 'todos bloqueados'})")

    @staticmethod
    def _converter(resp, modelo: str) -> RespostaLLM:
        um = resp.usage_metadata
        uso = Uso(
            entrada=(um.prompt_token_count or 0) if um else 0,
            saida=(um.candidates_token_count or 0) if um else 0,
            raciocinio=(getattr(um, "thoughts_token_count", 0) or 0) if um else 0,
            chamadas=1,
        )
        cand = resp.candidates[0] if resp.candidates else None
        partes = (cand.content.parts or []) if cand and cand.content else []
        texto = "".join(p.text for p in partes if p.text and not getattr(p, "thought", False))
        chamadas = [ChamadaFuncao(fc.name, dict(fc.args or {})) for fc in (resp.function_calls or [])]
        return RespostaLLM(
            texto=texto or None,
            chamadas=chamadas,
            uso=uso,
            bruto=cand.content if cand else None,
            motivo_fim=f"{modelo}:{cand.finish_reason}" if cand and cand.finish_reason else modelo,
        )
