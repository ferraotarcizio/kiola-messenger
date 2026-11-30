"""Loading, idle release and query instruction of the embedding client (no real model)."""
import time

import pytest

from app.integrations.embeddings import client


class FakeModel:
    def __init__(self):
        self.prompts: list[str] = []

    def encode(self, texts, **kwargs):
        self.prompts.extend(texts)
        return [[1.0, 0.0] for _ in texts]


@pytest.fixture(autouse=True)
def _fresh_client(monkeypatch):
    client.release_model()
    loads = {"count": 0}
    model = FakeModel()

    def fake_load():
        if client._model is None:
            loads["count"] += 1
            client._model = model
        return client._model

    monkeypatch.setattr(client, "_load", fake_load)
    monkeypatch.setenv("EMBEDDING_IDLE_SECONDS", "0.3")
    yield loads, model
    client.release_model()


def test_questions_carry_the_instruction_and_passages_do_not(_fresh_client):
    _, model = _fresh_client
    client.embed_question("  When do I plant?  ")
    client.embed_documents(["A passage."])
    assert model.prompts[0].startswith("Instruct: ")
    assert model.prompts[0].endswith("\nQuery:When do I plant?")
    assert model.prompts[1] == "A passage."


def test_the_model_is_released_after_the_idle_time_and_loaded_again_on_demand(_fresh_client):
    loads, _ = _fresh_client
    client.embed_question("first")
    assert client._model is not None and loads["count"] == 1

    time.sleep(0.8)
    assert client._model is None

    client.embed_question("second")
    assert client._model is not None and loads["count"] == 2


def test_use_postpones_the_release(_fresh_client):
    client.embed_question("a")
    time.sleep(0.2)
    client.embed_question("b")
    time.sleep(0.2)
    assert client._model is not None  # 0.4 s since the first use, but only 0.2 s since the last
    time.sleep(0.5)
    assert client._model is None


def test_release_is_safe_when_nothing_is_loaded():
    client.release_model()
    client.release_model()
    assert client._model is None


def test_empty_input_does_not_load_the_model(_fresh_client):
    loads, _ = _fresh_client
    assert client.embed_documents([]) == []
    assert loads["count"] == 0
