"""Leitura dos chunks e extração de metadados a partir do nome do arquivo.

O README do desafio define que cada arquivo em ``chunks/`` contém somente o
texto original do chunk e que o nome do arquivo traz o identificador e o
título. Exemplos de nomes aceitos:

    006_limite_alimentacao.txt
    006 - Limite de alimentação.md
    chunk_006-Limite-de-Alimentacao.txt
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = {".txt", ".md", ""}

_FILENAME_RE = re.compile(r"^(?:chunk[\s_\-]*)?(?P<id>\d+)[\s_\-.:]*(?P<title>.*)$", re.IGNORECASE)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    title: str
    text: str
    source: str

    @property
    def metadata(self) -> dict[str, str]:
        return {"chunk_id": self.chunk_id, "title": self.title, "source": self.source}


def parse_filename(filename: str) -> tuple[str, str]:
    """Extrai (identificador, título) do nome de um arquivo de chunk."""
    stem = Path(filename).stem if Path(filename).suffix.lower() in SUPPORTED_EXTENSIONS else filename
    match = _FILENAME_RE.match(stem.strip())
    if not match:
        # Sem número no nome: usa o próprio nome como id e título.
        return stem, _humanize(stem)
    chunk_id = match.group("id").zfill(3)
    title = _humanize(match.group("title")) or f"Chunk {chunk_id}"
    return chunk_id, title


def _humanize(raw: str) -> str:
    text = re.sub(r"[_\-]+", " ", raw)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:1].upper() + text[1:] if text else text


def load_chunks(chunks_dir: Path) -> list[Chunk]:
    if not chunks_dir.is_dir():
        raise FileNotFoundError(f"Pasta de chunks não encontrada: {chunks_dir}")

    chunks: list[Chunk] = []
    seen: set[str] = set()
    for path in sorted(chunks_dir.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        chunk_id, title = parse_filename(path.name)
        if chunk_id in seen:
            raise ValueError(f"Identificador de chunk duplicado: {chunk_id} ({path.name})")
        seen.add(chunk_id)
        chunks.append(Chunk(chunk_id=chunk_id, title=title, text=text, source=path.name))

    if not chunks:
        raise ValueError(f"Nenhum chunk encontrado em {chunks_dir}")
    return chunks
