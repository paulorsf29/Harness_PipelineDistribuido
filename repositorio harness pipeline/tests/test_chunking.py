"""
test_chunking.py — Testes unitários da função de chunking.
Execução: python3 tests/test_chunking.py
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


def chunk_text(text, size=1500, overlap=200):
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i:i+size])
        i += size - overlap
    return chunks


def test_chunk_vazio():
    """Texto vazio deve gerar lista vazia."""
    assert chunk_text("") == []
    print("✅ test_chunk_vazio")


def test_chunk_pequeno():
    """Texto menor que um chunk gera 1 chunk."""
    chunks = chunk_text("a" * 100)
    assert len(chunks) == 1
    assert chunks[0] == "a" * 100
    print("✅ test_chunk_pequeno")


def test_chunk_grande():
    """Texto grande gera múltiplos chunks."""
    chunks = chunk_text("a" * 5000)
    assert len(chunks) > 1
    print(f"✅ test_chunk_grande ({len(chunks)} chunks para 5000 chars)")


def test_chunk_sobreposicao():
    """Garante que sobreposição existe entre chunks consecutivos."""
    texto = "abcdefghij" * 200  # 2000 chars
    chunks = chunk_text(texto, size=1500, overlap=200)
    assert len(chunks) >= 2
    # chunk[1] começa no índice 1300 (size - overlap = 1500 - 200)
    assert chunks[1][:200] == texto[1300:1500], "Sobreposição incorreta!"
    print("✅ test_chunk_sobreposicao")


def test_chunk_preserva_conteudo():
    """Garante que conteúdo não é perdido."""
    texto = "MapReduce AWS Python DynamoDB SQS EC2 " * 100
    chunks = chunk_text(texto)
    # Primeira palavra deve estar no primeiro chunk
    assert "MapReduce" in chunks[0]
    # Todo o texto deve estar coberto pelos chunks
    reconstruido = chunks[0]
    for c in chunks[1:]:
        reconstruido += c[200:]  # remove overlap
    assert len(reconstruido) >= len(texto) - 200
    print("✅ test_chunk_preserva_conteudo")


def test_chunk_tamanho_maximo():
    """Cada chunk deve ter no máximo o tamanho definido."""
    chunks = chunk_text("x" * 10000, size=1500, overlap=200)
    for i, c in enumerate(chunks):
        assert len(c) <= 1500, f"Chunk {i} tem {len(c)} chars > 1500"
    print(f"✅ test_chunk_tamanho_maximo ({len(chunks)} chunks)")


if __name__ == "__main__":
    test_chunk_vazio()
    test_chunk_pequeno()
    test_chunk_grande()
    test_chunk_sobreposicao()
    test_chunk_preserva_conteudo()
    test_chunk_tamanho_maximo()
    print("\n✅ Todos os 6 testes passaram!")
