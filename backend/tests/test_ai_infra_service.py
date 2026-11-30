"""AI model management: scope isolation, limits, preferred model, secrets and URLs."""

import uuid

import pytest
from sqlalchemy import func, select, text

from app.core import crypto
from app.core.pagination import PaginationParams
from app.integrations.llm import urls
from app.modules.ai_infra import service
from app.modules.ai_infra.models import AIModel
from app.modules.ai_infra.schemas import AIModelCreateRequest, AIModelUpdateRequest
from tests.ai_factory import make_model, make_tenant, new_encryption_key

PAGE = PaginationParams(page=1, page_size=100)


@pytest.fixture(autouse=True)
def _encryption(monkeypatch):
    monkeypatch.setenv(crypto.KEY_ENV_VAR, new_encryption_key())
    monkeypatch.setenv("AI_ALLOW_PRIVATE_BASE_URL", "false")
    # No network: every host resolves to a public address unless a test says otherwise.
    monkeypatch.setattr(urls, "_resolve", lambda host, port: ["93.184.216.34"])


@pytest.fixture
def two_tenants(db_session):
    return make_tenant(db_session), make_tenant(db_session)


def _stored_key(db, model_id) -> str:
    return db.scalar(select(AIModel.api_key).where(AIModel.id == model_id))


def test_first_model_of_a_scope_is_preferred_and_the_second_is_not(db_session):
    tenant = make_tenant(db_session)
    first = make_model(db_session, tenant.institution.id, tenant.user.id, "First")
    second = make_model(db_session, tenant.institution.id, tenant.user.id, "Second")
    assert first.is_preferred is True
    assert second.is_preferred is False


def test_the_key_is_stored_encrypted_and_never_returned(db_session):
    tenant = make_tenant(db_session)
    created = make_model(db_session, tenant.institution.id, tenant.user.id, api_key="sk-secret-123")
    assert created.api_key == crypto.MASK
    stored = _stored_key(db_session, created.id)
    assert "sk-secret-123" not in stored
    items, _ = service.list_models(db_session, tenant.institution.id, PAGE)
    assert [item.api_key for item in items] == [crypto.MASK]
    assert "sk-secret-123" not in repr(items)


def test_lists_are_confined_to_the_scope(db_session, two_tenants):
    first, second = two_tenants
    make_model(db_session, first.institution.id, first.user.id, "Mine")
    make_model(db_session, second.institution.id, second.user.id, "Theirs")
    make_model(db_session, None, first.user.id, "Platform")
    mine, _ = service.list_models(db_session, first.institution.id, PAGE)
    platform, _ = service.list_models(db_session, None, PAGE)
    assert [item.display_name for item in mine] == ["Mine"]
    assert [item.display_name for item in platform] == ["Platform"]


def test_list_uses_one_statement(db_session, statement_counter):
    tenant = make_tenant(db_session)
    for index in range(3):
        make_model(db_session, tenant.institution.id, tenant.user.id, f"M{index}")
    scope = tenant.institution.id  # read now: a commit expires the row, and reading reloads it
    statement_counter.reset()
    service.list_models(db_session, scope, PAGE)
    assert statement_counter.count == 1, statement_counter.statements


def test_another_scope_cannot_update_select_or_delete(db_session, two_tenants):
    first, second = two_tenants
    model = make_model(db_session, first.institution.id, first.user.id, "Mine")
    other_scope = second.institution.id
    with pytest.raises(service.AIModelNotFoundError):
        service.update_model(
            db_session, other_scope, model.id, AIModelUpdateRequest(display_name="X")
        )
    with pytest.raises(service.AIModelNotFoundError):
        service.select_model(db_session, other_scope, model.id)
    with pytest.raises(service.AIModelNotFoundError):
        service.delete_model(db_session, other_scope, model.id)
    # The platform scope is another scope too.
    with pytest.raises(service.AIModelNotFoundError):
        service.delete_model(db_session, None, model.id)
    assert db_session.scalar(select(func.count(AIModel.id))) == 1


def test_an_institution_cannot_touch_a_platform_model(db_session):
    tenant = make_tenant(db_session)
    platform = make_model(db_session, None, tenant.user.id, "Platform")
    with pytest.raises(service.AIModelNotFoundError):
        service.delete_model(db_session, tenant.institution.id, platform.id)
    service.delete_model(db_session, None, platform.id)


def test_a_malformed_id_is_not_found(db_session):
    tenant = make_tenant(db_session)
    with pytest.raises(service.AIModelNotFoundError):
        service.delete_model(db_session, tenant.institution.id, "not-a-uuid")


def test_a_scope_holds_at_most_twenty_models(db_session, two_tenants):
    first, second = two_tenants
    for index in range(service.MAX_MODELS_PER_SCOPE):
        make_model(db_session, first.institution.id, first.user.id, f"M{index}")
    with pytest.raises(service.AIModelLimitError):
        make_model(db_session, first.institution.id, first.user.id, "One too many")
    # The limit is per scope.
    make_model(db_session, second.institution.id, second.user.id, "Other scope")
    make_model(db_session, None, first.user.id, "Platform")


def test_display_names_are_unique_per_scope_ignoring_case(db_session, two_tenants):
    first, second = two_tenants
    make_model(db_session, first.institution.id, first.user.id, "GPT Main")
    with pytest.raises(service.DuplicateAIModelNameError):
        make_model(db_session, first.institution.id, first.user.id, "gpt main")
    make_model(db_session, second.institution.id, second.user.id, "GPT Main")
    make_model(db_session, None, first.user.id, "GPT Main")
    with pytest.raises(service.DuplicateAIModelNameError):
        make_model(db_session, None, first.user.id, "GPT MAIN")


def test_rename_to_a_taken_name_is_refused(db_session):
    tenant = make_tenant(db_session)
    scope = tenant.institution.id
    make_model(db_session, scope, tenant.user.id, "One")
    two = make_model(db_session, scope, tenant.user.id, "Two")
    with pytest.raises(service.DuplicateAIModelNameError):
        service.update_model(db_session, scope, two.id, AIModelUpdateRequest(display_name="one"))
    renamed = service.update_model(
        db_session, scope, two.id, AIModelUpdateRequest(display_name="TWO")
    )
    assert renamed.display_name == "TWO"


def test_select_moves_the_preference_and_keeps_one_per_scope(db_session):
    tenant = make_tenant(db_session)
    scope = tenant.institution.id
    first = make_model(db_session, scope, tenant.user.id, "First")
    second = make_model(db_session, scope, tenant.user.id, "Second")
    service.select_model(db_session, scope, second.id)
    service.select_model(db_session, scope, second.id)  # already preferred: no change
    items, _ = service.list_models(db_session, scope, PAGE)
    assert {item.id: item.is_preferred for item in items} == {first.id: False, second.id: True}


def test_the_database_refuses_two_preferred_models_in_a_scope(db_session):
    tenant = make_tenant(db_session)
    scope = tenant.institution.id
    make_model(db_session, scope, tenant.user.id, "First")
    second = make_model(db_session, scope, tenant.user.id, "Second")
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError):
        db_session.execute(
            text("UPDATE ai_models SET is_preferred = true WHERE id = :id"), {"id": second.id}
        )


def test_a_blank_or_masked_key_keeps_the_stored_key_and_a_new_one_replaces_it(db_session):
    tenant = make_tenant(db_session)
    scope = tenant.institution.id
    model = make_model(db_session, scope, tenant.user.id, api_key="sk-original")
    before = _stored_key(db_session, model.id)
    for kept in ("", "   ", crypto.MASK):
        service.update_model(db_session, scope, model.id, AIModelUpdateRequest(api_key=kept))
        assert _stored_key(db_session, model.id) == before
    service.update_model(db_session, scope, model.id, AIModelUpdateRequest(api_key="sk-new"))
    assert service.get_ai_provider(db_session, tenant.institution.id).api_key == "sk-new"


def test_only_the_fields_present_in_the_payload_change(db_session):
    tenant = make_tenant(db_session)
    scope = tenant.institution.id
    model = make_model(db_session, scope, tenant.user.id, "Keep", model_name="gpt-a")
    updated = service.update_model(
        db_session, scope, model.id, AIModelUpdateRequest(model_name="gpt-b")
    )
    assert (updated.display_name, updated.model_name) == ("Keep", "gpt-b")


@pytest.mark.parametrize(
    "payload",
    [
        AIModelCreateRequest(display_name="", model_name="m", api_key="k"),
        AIModelCreateRequest(display_name="n", model_name="  ", api_key="k"),
        AIModelCreateRequest(display_name="n", model_name="m", api_key=""),
        AIModelCreateRequest(display_name="x" * 101, model_name="m", api_key="k"),
    ],
)
def test_blank_or_long_values_are_refused(db_session, payload):
    tenant = make_tenant(db_session)
    with pytest.raises(service.InvalidAIModelInputError):
        service.create_model(db_session, tenant.institution.id, tenant.user.id, payload)
    assert db_session.scalar(select(func.count(AIModel.id))) == 0


def test_a_missing_encryption_key_refuses_to_store_a_key(db_session, monkeypatch):
    tenant = make_tenant(db_session)
    monkeypatch.delenv(crypto.KEY_ENV_VAR)
    with pytest.raises(service.EncryptionNotConfiguredError):
        make_model(db_session, tenant.institution.id, tenant.user.id)


# --------------------------------------------------------------------------- get_ai_provider


def test_the_institution_model_wins_over_the_platform_model(db_session):
    tenant = make_tenant(db_session)
    make_model(db_session, None, tenant.user.id, "Platform", api_key="sk-platform", model_name="p")
    make_model(
        db_session, tenant.institution.id, tenant.user.id, "Own", api_key="sk-own", model_name="o"
    )
    resolved = service.get_ai_provider(db_session, tenant.institution.id)
    assert (resolved.model_name, resolved.api_key) == ("o", "sk-own")
    assert "sk-own" not in repr(resolved)


def test_the_platform_model_is_the_fallback(db_session, two_tenants):
    first, second = two_tenants
    make_model(db_session, None, first.user.id, "Platform", api_key="sk-platform", model_name="p")
    make_model(
        db_session, first.institution.id, first.user.id, "Own", api_key="sk-own", model_name="o"
    )
    assert service.get_ai_provider(db_session, second.institution.id).model_name == "p"


def test_deleting_the_preferred_model_falls_back_to_the_platform(db_session):
    tenant = make_tenant(db_session)
    make_model(db_session, None, tenant.user.id, "Platform", model_name="p")
    own = make_model(db_session, tenant.institution.id, tenant.user.id, "Own", model_name="o")
    service.delete_model(db_session, tenant.institution.id, own.id)
    assert service.get_ai_provider(db_session, tenant.institution.id).model_name == "p"


def test_a_scope_without_a_preferred_model_is_skipped(db_session):
    tenant = make_tenant(db_session)
    make_model(db_session, None, tenant.user.id, "Platform", model_name="p")
    own = make_model(db_session, tenant.institution.id, tenant.user.id, "Own", model_name="o")
    db_session.execute(
        text("UPDATE ai_models SET is_preferred = false WHERE id = :id"), {"id": own.id}
    )
    assert service.get_ai_provider(db_session, tenant.institution.id).model_name == "p"


def test_no_model_at_all_raises(db_session):
    tenant = make_tenant(db_session)
    with pytest.raises(service.NoAIModelError):
        service.get_ai_provider(db_session, tenant.institution.id)


def test_a_key_that_cannot_be_decrypted_is_unavailable_without_revealing_it(
    db_session, monkeypatch
):
    tenant = make_tenant(db_session)
    make_model(db_session, tenant.institution.id, tenant.user.id, api_key="sk-secret")
    monkeypatch.setenv(crypto.KEY_ENV_VAR, new_encryption_key())  # another key
    with pytest.raises(service.AIModelUnavailableError) as raised:
        service.get_ai_provider(db_session, tenant.institution.id)
    assert "sk-secret" not in raised.value.message


def test_get_ai_provider_reads_both_candidates_in_one_statement(db_session, statement_counter):
    tenant = make_tenant(db_session)
    make_model(db_session, None, tenant.user.id, "Platform")
    make_model(db_session, tenant.institution.id, tenant.user.id, "Own")
    scope = tenant.institution.id
    statement_counter.reset()
    service.get_ai_provider(db_session, scope)
    assert statement_counter.count == 1, statement_counter.statements


# --------------------------------------------------------------------------- base URL


def test_a_blank_url_means_the_openai_default(db_session):
    tenant = make_tenant(db_session)
    model = make_model(db_session, tenant.institution.id, tenant.user.id, base_url="  ")
    assert model.base_url is None


def test_a_public_https_url_is_accepted(db_session):
    tenant = make_tenant(db_session)
    model = make_model(
        db_session, tenant.institution.id, tenant.user.id, base_url="https://llm.example.org/v1"
    )
    assert model.base_url == "https://llm.example.org/v1"


@pytest.mark.parametrize(
    "url",
    [
        "http://llm.example.org/v1",
        "ftp://llm.example.org",
        "https://user:pass@llm.example.org/v1",
        "https:///nohost",
        "https://llm.example.org:notaport/v1",
        "not a url",
    ],
)
def test_unsafe_or_malformed_urls_are_refused(db_session, url):
    tenant = make_tenant(db_session)
    with pytest.raises(service.InvalidAIModelInputError):
        make_model(db_session, tenant.institution.id, tenant.user.id, base_url=url)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.5",
        "192.168.1.9",
        "169.254.169.254",
        "100.64.0.1",
        "::1",
        "::ffff:10.0.0.1",
    ],
)
def test_a_host_that_resolves_to_a_private_address_is_refused(db_session, monkeypatch, address):
    tenant = make_tenant(db_session)
    monkeypatch.setattr(urls, "_resolve", lambda host, port: ["93.184.216.34", address])
    with pytest.raises(service.InvalidAIModelInputError) as raised:
        make_model(
            db_session, tenant.institution.id, tenant.user.id, base_url="https://llm.example.org"
        )
    assert raised.value.message == "The URL must point to a public address."


def test_the_private_url_switch_allows_http_and_private_hosts(db_session, monkeypatch):
    tenant = make_tenant(db_session)
    monkeypatch.setenv("AI_ALLOW_PRIVATE_BASE_URL", "true")
    model = make_model(
        db_session, tenant.institution.id, tenant.user.id, base_url="http://localhost:11434/v1"
    )
    assert model.base_url == "http://localhost:11434/v1"


def test_ids_are_uuids_in_responses(db_session):
    tenant = make_tenant(db_session)
    model = make_model(db_session, tenant.institution.id, tenant.user.id)
    assert isinstance(model.id, uuid.UUID)
