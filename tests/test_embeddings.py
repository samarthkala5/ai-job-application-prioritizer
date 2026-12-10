"""Tests for the embedding engine (embeddings and long text handling)."""

from __future__ import annotations

# Import from backend
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from matching.embeddings import (
    _get_model,
    count_wordpieces,
    embed_long_text,
    embed_text,
    embed_texts,
    get_sentence_embedding_dimension,
)
from matching.similarity import compute_cosine_similarity


# ---------------------------------------------------------------------------
# Test embedding generation (existing functionality)
# ---------------------------------------------------------------------------
class TestEmbeddings:
    """Tests for SBERT embedding generation."""

    def test_embed_single_text(self) -> None:
        """Test embedding a single text string."""
        text = "This is a test sentence."
        embedding = embed_text(text)

        assert isinstance(embedding, list)
        assert len(embedding) > 0
        assert all(isinstance(x, float) for x in embedding)
        # Should be 384 dimensions for all-MiniLM-L6-v2
        assert len(embedding) == get_sentence_embedding_dimension()

    def test_embed_empty_string_raises(self) -> None:
        """Test that empty string raises ValueError."""
        with pytest.raises(ValueError):
            embed_text("")

    def test_embed_whitespace_only_raises(self) -> None:
        """Test that whitespace-only string raises ValueError."""
        with pytest.raises(ValueError):
            embed_text("   \n\t  ")

    def test_embed_multiple_texts(self) -> None:
        """Test embedding multiple texts."""
        texts = [
            "First test sentence.",
            "Second test sentence with different words.",
            "Third sentence here.",
        ]
        embeddings = embed_texts(texts)

        assert isinstance(embeddings, list)
        assert len(embeddings) == len(texts)
        for emb in embeddings:
            assert isinstance(emb, list)
            assert len(emb) == get_sentence_embedding_dimension()
            assert all(isinstance(x, float) for x in emb)

    def test_embed_multiple_with_empty_raises(self) -> None:
        """Test that embedding list with empty string raises ValueError."""
        with pytest.raises(ValueError):
            embed_texts(["Valid text", "", "Another valid"])

    def test_model_loads_only_once(self) -> None:
        """Verify that the model is loaded only once (cached)."""
        # Call embed_text multiple times - should not reload model
        text1 = "First test"
        text2 = "Second test"

        emb1 = embed_text(text1)
        emb2 = embed_text(text2)

        # Both should return valid embeddings
        assert len(emb1) == get_sentence_embedding_dimension()
        assert len(emb2) == get_sentence_embedding_dimension()
        # They should be different (different inputs)
        assert emb1 != emb2

    def test_embedding_dimension(self) -> None:
        """Test that get_sentence_embedding_dimension returns correct value."""
        dim = get_sentence_embedding_dimension()
        assert dim == 384  # all-MiniLM-L6-v2 dimension

    def test_get_model_singleton(self) -> None:
        """Test that _get_model returns the same instance."""
        model1 = _get_model()
        model2 = _get_model()
        assert model1 is model2


# ---------------------------------------------------------------------------
# Test word-piece counting
# ---------------------------------------------------------------------------
class TestWordPieceCounting:
    """Tests for count_wordpieces function."""

    def test_count_wordpieces_short_text(self) -> None:
        """Test counting word-pieces for short text."""
        text = "Hello world"
        count = count_wordpieces(text)
        assert isinstance(count, int)
        assert count > 0

    def test_count_wordpieces_empty_string(self) -> None:
        """Test counting word-pieces for empty string."""
        count = count_wordpieces("")
        assert count == 0


# ---------------------------------------------------------------------------
# Test embed_long_text
# ---------------------------------------------------------------------------
class TestEmbedLongText:
    """Tests for embed_long_text function."""

    def test_embed_long_text_returns_384_floats(self) -> None:
        """Test that embed_long_text returns 384 floats."""
        text = "This is a test sentence."
        embedding = embed_long_text(text)
        assert isinstance(embedding, list)
        assert len(embedding) == 384
        assert all(isinstance(x, float) for x in embedding)

    def test_embed_long_text_raises_on_empty(self) -> None:
        """Test that embed_long_text raises ValueError on empty/whitespace."""
        with pytest.raises(ValueError):
            embed_long_text("")
        with pytest.raises(ValueError):
            embed_long_text("   \n\t  ")

    def test_embed_long_text_short_text_equals_embed_text(self) -> None:
        """Test that short text (<= window_words) gives same result as embed_text."""
        text = "Short text for testing"
        emb_long = embed_long_text(text)
        emb_normal = embed_text(text)
        cosine = compute_cosine_similarity(emb_long, emb_normal)
        assert cosine > 0.9999

    def test_embed_long_text_tail_ignored_by_embed_text(self) -> None:
        """embed_text ignores the tail past 256 word-pieces; embed_long_text captures it."""
        # Create a long text that exceeds 256 word-pieces
        a = "Python developer with machine learning experience. " * 60
        b = a + " Kubernetes Terraform Rust Haskell."

        # embed_text should ignore the tail, so similarity should be very high
        emb_a = embed_text(a)
        emb_b = embed_text(b)
        cosine_embed_text = compute_cosine_similarity(emb_a, emb_b)
        assert cosine_embed_text > 0.9999, "embed_text ignores tail, so should be nearly identical"

        # embed_long_text should capture the difference
        emb_long_a = embed_long_text(a)
        emb_long_b = embed_long_text(b)
        cosine_embed_long = compute_cosine_similarity(emb_long_a, emb_long_b)

        # embed_long_text similarity should be LOWER (more discriminative) than embed_text
        assert cosine_embed_long < cosine_embed_text, (
            f"embed_long_text cosine ({cosine_embed_long:.6f}) should be < "
            f"embed_text cosine ({cosine_embed_text:.6f}) because it captures tail differences"
        )

    def test_embed_long_text_norm_is_one(self) -> None:
        """Test that embed_long_text returns normalized vectors (norm = 1)."""
        a = "Python developer with machine learning experience. " * 60
        emb_long = embed_long_text(a)
        norm = np.linalg.norm(emb_long)
        assert abs(norm - 1.0) < 1e-6


# ---------------------------------------------------------------------------
# Shared embedding cache (one process serves every web-app visitor)
# ---------------------------------------------------------------------------
class TestEmbeddingCache:
    """A repeat text is served from the cache, unchanged, without the model."""

    @staticmethod
    def _module():  # noqa: ANN205
        import matching.embeddings as emb

        return emb

    def test_hit_skips_the_model_and_returns_the_same_vector(self, monkeypatch) -> None:  # noqa: ANN001
        emb = self._module()
        emb.clear_embedding_cache()
        long_text = " ".join(f"word{i}" for i in range(300))
        first_short, first_long = embed_text("cached text"), embed_long_text(long_text)

        def _boom(*_a, **_k):  # noqa: ANN002, ANN003, ANN202
            raise AssertionError("model called on a cache hit")

        monkeypatch.setattr(emb, "_get_model", _boom)
        assert embed_text("cached text") == first_short
        assert embed_long_text(long_text) == first_long

    def test_cached_vector_matches_a_fresh_encode(self) -> None:
        emb = self._module()
        text = " ".join(f"token{i}" for i in range(200))
        emb.clear_embedding_cache()
        fresh = embed_long_text(text)
        emb.clear_embedding_cache()
        assert embed_long_text(text) == fresh

    def test_callers_cannot_mutate_the_cache(self) -> None:
        emb = self._module()
        emb.clear_embedding_cache()
        vec = embed_text("mutable")
        vec[0] = 99.0
        assert embed_text("mutable")[0] != 99.0

    def test_cache_is_bounded_and_keys_hold_no_text(self, monkeypatch) -> None:  # noqa: ANN001
        emb = self._module()
        emb.clear_embedding_cache()
        monkeypatch.setattr(emb, "CACHE_SIZE", 3)
        for i in range(5):
            embed_text(f"resume number {i}")
        assert emb.embedding_cache_size() == 3
        assert all(len(k) == 64 and "resume" not in k for k in emb._cache)
