"""Tipos compartilhados pelo harness."""
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Uso:
    entrada: int = 0
    saida: int = 0
    raciocinio: int = 0
    chamadas: int = 0

    @property
    def total(self) -> int:
        return self.entrada + self.saida + self.raciocinio

    def somar(self, outro: "Uso") -> None:
        self.entrada += outro.entrada
        self.saida += outro.saida
        self.raciocinio += outro.raciocinio
        self.chamadas += outro.chamadas


@dataclass
class ChamadaFuncao:
    nome: str
    args: dict[str, Any]


@dataclass
class RespostaLLM:
    texto: str | None
    chamadas: list[ChamadaFuncao]
    uso: Uso
    bruto: Any = None          # conteúdo original do modelo (guarda thought signatures)
    motivo_fim: str | None = None


@dataclass
class Ferramenta:
    """Declaração compacta de uma ferramenta + a função Python que a executa."""
    nome: str
    descricao: str             # 1 linha (REGRAS_TOKENS.md §6)
    parametros: dict[str, dict]  # nome -> {type, enum?, minimum?, maximum?, default?}
    funcao: Callable[..., Any]
    obrigatorios: tuple[str, ...] = ()
    efeito_colateral: bool = False   # ex.: enviar_alerta — nunca vai para o cache

    def schema(self) -> dict:
        props = {
            k: {kk: vv for kk, vv in v.items() if kk in ("type", "enum", "description")}
            for k, v in self.parametros.items()
        }
        return {"type": "OBJECT", "properties": props, "required": list(self.obrigatorios)}


@dataclass
class RespostaAgente:
    texto: str
    ferramentas: list[str] = field(default_factory=list)
    uso: Uso = field(default_factory=Uso)
    cache: bool = False
    verificado: bool = True
    motivo: str | None = None   # recusa | orcamento | erro | limite_passos
    trace_id: str = ""
    evidencias: list[Any] = field(default_factory=list)

    def publico(self) -> dict:
        """O que o usuário final vê: só a resposta. Bastidores ficam no trace (REGRAS_AGENTE.md §3)."""
        return {"resposta": self.texto,
                "status": "ok" if self.motivo in (None, "recusa", "limite_passos") else "indisponivel"}

    def interno(self) -> dict:
        """Detalhes para operação/evals — nunca enviados ao navegador."""
        return {
            "resposta": self.texto,
            "ferramentas": self.ferramentas,
            "tokens": {"entrada": self.uso.entrada, "saida": self.uso.saida,
                       "raciocinio": self.uso.raciocinio, "total": self.uso.total},
            "cache": self.cache,
            "verificado": self.verificado,
            "motivo": self.motivo,
            "trace_id": self.trace_id,
        }
