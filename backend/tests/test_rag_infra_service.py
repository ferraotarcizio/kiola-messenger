"""Upload rules, listing and deleting documents (design properties 5, 8 and 9)."""

import uuid

import pytest
from sqlalchemy import func, select

from app.core.pagination import PaginationParams
from app.integrations.storage import client as storage
from app.modules.messaging.enums import GroupStatus
from app.modules.rag_infra import service
from app.modules.rag_infra.enums import DocumentStatus
from app.modules.rag_infra.models import Document, DocumentChunk
from tests.rag_factory import axis, make_chunk, make_document, make_tenant

PDF = b"%PDF-1.4\n% a tiny body\n"


class Storage:
    """Records the calls the service makes to the object storage."""

    def __init__(self):
        self.put: dict[str, bytes] = {}
        self.deleted: list[str] = []


@pytest.fixture
def fake_storage(monkeypatch):
    recorder = Storage()
    monkeypatch.setattr(storage, "put_pdf", lambda key, data: recorder.put.__setitem__(key, data))
    monkeypatch.setattr(storage, "delete_object", lambda key: recorder.deleted.append(key))
    return recorder


@pytest.fixture
def dispatched(monkeypatch):
    calls: list[uuid.UUID] = []
    monkeypatch.setattr(service, "_dispatch_ingestion", calls.append)
    return calls


def _upload(db, tenant, content=PDF, filename="guide.pdf", group=None):
    return service.upload_document(
        db,
        tenant.institution.id,
        tenant.user.id,
        (group or tenant.group).id,
        filename,
        content,
    )


# --------------------------------------------------------------------------- upload
def test_upload_stores_the_pdf_creates_a_pending_document_and_queues_it(
    db_session, fake_storage, dispatched
):
    tenant = make_tenant(db_session)
    document, group_name = _upload(db_session, tenant)

    assert group_name == tenant.group.name
    assert document.status == DocumentStatus.PENDING
    assert document.filename == "guide.pdf"
    expected_key = f"documents/{tenant.institution.id}/{tenant.group.id}/{document.id}.pdf"
    assert document.storage_key == expected_key
    assert fake_storage.put == {expected_key: PDF}
    assert dispatched == [document.id]


@pytest.mark.parametrize(
    ("filename", "content", "message"),
    [
        ("notes.txt", PDF, "Only PDF files are allowed!"),
        ("fake.pdf", b"PK\x03\x04 not a pdf", "Only PDF files are allowed!"),
        ("empty.pdf", b"", "The file is empty!"),
        (
            "big.pdf",
            b"%PDF-" + b"0" * service.MAX_DOCUMENT_BYTES,
            "The file exceeds the 3 MB limit!",
        ),
    ],
)
def test_invalid_files_are_rejected_before_anything_is_stored(
    db_session, fake_storage, dispatched, filename, content, message
):
    tenant = make_tenant(db_session)
    with pytest.raises(service.InvalidFileError) as info:
        _upload(db_session, tenant, content=content, filename=filename)
    assert info.value.message == message
    assert fake_storage.put == {} and dispatched == []
    assert db_session.scalar(select(func.count()).select_from(Document)) == 0


def test_the_filename_is_reduced_to_its_base_name(db_session, fake_storage, dispatched):
    tenant = make_tenant(db_session)
    document, _ = _upload(db_session, tenant, filename="..\\..\\secret/dir\\guide.PDF")
    assert document.filename == "guide.PDF"
    assert ".." not in document.storage_key


def test_the_same_file_cannot_be_added_twice_to_a_group_but_can_to_another(
    db_session, fake_storage, dispatched
):
    tenant = make_tenant(db_session, ("One", "Two"))
    _upload(db_session, tenant, group=tenant.groups[0])
    with pytest.raises(service.DuplicateDocumentError) as info:
        _upload(db_session, tenant, group=tenant.groups[0])
    assert info.value.message == "The document already exists!"
    _upload(db_session, tenant, group=tenant.groups[1])
    assert len(dispatched) == 2


def test_an_inactive_group_refuses_uploads(db_session, fake_storage, dispatched):
    tenant = make_tenant(db_session)
    tenant.group.status = GroupStatus.INACTIVE
    db_session.flush()
    with pytest.raises(service.GroupInactiveError) as info:
        _upload(db_session, tenant)
    assert info.value.message == "You cannot upload documents to an inactive group!"
    assert fake_storage.put == {}


def test_a_group_of_another_institution_looks_unknown(db_session, fake_storage, dispatched):
    tenant_a = make_tenant(db_session)
    tenant_b = make_tenant(db_session)
    with pytest.raises(service.GroupNotFoundError):
        service.upload_document(
            db_session, tenant_b.institution.id, tenant_b.user.id, tenant_a.group.id, "a.pdf", PDF
        )


def test_a_storage_failure_leaves_no_document(db_session, monkeypatch, dispatched):
    def broken(key, data):
        raise storage.StorageError("down")

    monkeypatch.setattr(storage, "put_pdf", broken)
    tenant = make_tenant(db_session)
    with pytest.raises(service.StoreDocumentError):
        _upload(db_session, tenant)
    assert db_session.scalar(select(func.count()).select_from(Document)) == 0
    assert dispatched == []


def test_a_queue_failure_removes_the_document_and_the_stored_pdf(
    db_session, fake_storage, monkeypatch
):
    def broken(document_id):
        raise ConnectionError("broker down")

    monkeypatch.setattr(service, "_dispatch_ingestion", broken)
    tenant = make_tenant(db_session)
    with pytest.raises(service.QueueDocumentError):
        _upload(db_session, tenant)
    assert db_session.scalar(select(func.count()).select_from(Document)) == 0
    assert len(fake_storage.deleted) == 1 and fake_storage.deleted[0] in fake_storage.put


def test_a_group_cannot_have_more_than_three_documents(db_session, fake_storage, dispatched):
    tenant = make_tenant(db_session, ("One", "Two"))
    for index in range(service.MAX_DOCUMENTS_PER_GROUP):
        _upload(db_session, tenant, content=PDF + str(index).encode(), group=tenant.groups[0])

    with pytest.raises(service.DocumentLimitError) as info:
        _upload(db_session, tenant, content=PDF + b"new", group=tenant.groups[0])
    assert info.value.message == "A group cannot have more than 3 documents!"
    assert len(dispatched) == 3

    # A repeated file is still reported as a duplicate, not as a limit problem.
    with pytest.raises(service.DuplicateDocumentError):
        _upload(db_session, tenant, content=PDF + b"0", group=tenant.groups[0])
    # The limit is per group.
    _upload(db_session, tenant, content=PDF + b"new", group=tenant.groups[1])


def test_failed_documents_do_not_count_and_deleting_frees_a_slot(
    db_session, fake_storage, dispatched
):
    tenant = make_tenant(db_session)
    make_document(db_session, tenant, status=DocumentStatus.FAILED)
    ready = [make_document(db_session, tenant) for _ in range(2)]
    assert service.count_documents(db_session, tenant.institution.id, tenant.group.id) == 2

    _upload(db_session, tenant, content=PDF + b"third")  # the failed one did not take a slot
    with pytest.raises(service.DocumentLimitError):
        _upload(db_session, tenant, content=PDF + b"fourth")

    service.delete_document(db_session, tenant.institution.id, ready[0].id)
    _upload(db_session, tenant, content=PDF + b"fourth")


def test_count_documents_is_scoped_to_the_institution_and_group(db_session):
    tenant_a = make_tenant(db_session, ("One", "Two"))
    tenant_b = make_tenant(db_session)
    make_document(db_session, tenant_a, group=tenant_a.groups[0])
    make_document(db_session, tenant_a, group=tenant_a.groups[1])
    make_document(db_session, tenant_b)
    count = service.count_documents
    assert count(db_session, tenant_a.institution.id, tenant_a.groups[0].id) == 1
    assert count(db_session, tenant_b.institution.id, tenant_a.groups[0].id) == 0


# --------------------------------------------------------------------------- list and get
def test_listing_is_scoped_filtered_and_runs_one_query(db_session, statement_counter):
    tenant_a = make_tenant(db_session, ("Alpha", "Beta", "Gamma"))
    tenant_b = make_tenant(db_session)
    for group in tenant_a.groups:
        make_document(db_session, tenant_a, group=group, filename=f"{group.name}.pdf")
    make_document(db_session, tenant_b, filename="other.pdf")
    make_document(db_session, tenant_a, status=DocumentStatus.PROCESSING, filename="busy.pdf")

    institution_id = tenant_a.institution.id  # load before counting
    statement_counter.reset()
    rows, page = service.list_documents(db_session, institution_id, PaginationParams())
    assert statement_counter.count == 1
    assert {document.filename for document, _ in rows} == {
        "Alpha.pdf",
        "Beta.pdf",
        "Gamma.pdf",
        "busy.pdf",
    }
    assert {name for _, name in rows} == {"Alpha", "Beta", "Gamma"}
    assert not page.has_next and not page.has_previous

    busy, _ = service.list_documents(
        db_session,
        tenant_a.institution.id,
        PaginationParams(),
        statuses=[DocumentStatus.PENDING, DocumentStatus.PROCESSING],
    )
    assert [document.filename for document, _ in busy] == ["busy.pdf"]

    only_beta, _ = service.list_documents(
        db_session, tenant_a.institution.id, PaginationParams(), group_id=tenant_a.groups[1].id
    )
    assert [document.filename for document, _ in only_beta] == ["Beta.pdf"]


def test_listing_is_paginated_with_a_look_ahead_row(db_session):
    tenant = make_tenant(db_session)
    for index in range(5):
        make_document(db_session, tenant, filename=f"d{index}.pdf")
    first, page1 = service.list_documents(
        db_session, tenant.institution.id, PaginationParams(page=1, page_size=2)
    )
    last, page3 = service.list_documents(
        db_session, tenant.institution.id, PaginationParams(page=3, page_size=2)
    )
    assert len(first) == 2 and page1.has_next and not page1.has_previous
    assert len(last) == 1 and not page3.has_next and page3.has_previous


def test_get_document_is_scoped_to_the_institution(db_session):
    tenant_a = make_tenant(db_session)
    tenant_b = make_tenant(db_session)
    document = make_document(db_session, tenant_a)
    found, _ = service.get_document(db_session, tenant_a.institution.id, document.id)
    assert found.id == document.id
    for institution_id, document_id in (
        (tenant_b.institution.id, document.id),
        (tenant_a.institution.id, uuid.uuid4()),
        (tenant_a.institution.id, "nope"),
    ):
        with pytest.raises(service.DocumentNotFoundError) as info:
            service.get_document(db_session, institution_id, document_id)
        assert info.value.message == "Document not found!"


# --------------------------------------------------------------------------- delete
def test_delete_removes_the_row_the_chunks_and_the_stored_pdf(db_session, fake_storage):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    make_chunk(db_session, document, 0, "x", axis(0))
    key = document.storage_key

    service.delete_document(db_session, tenant.institution.id, document.id)

    assert db_session.scalar(select(func.count()).select_from(Document)) == 0
    assert db_session.scalar(select(func.count()).select_from(DocumentChunk)) == 0
    assert fake_storage.deleted == [key]


def test_delete_is_refused_while_processing_and_for_other_institutions(db_session, fake_storage):
    tenant_a = make_tenant(db_session)
    tenant_b = make_tenant(db_session)
    busy = make_document(db_session, tenant_a, status=DocumentStatus.PROCESSING)
    with pytest.raises(service.DocumentBusyError) as info:
        service.delete_document(db_session, tenant_a.institution.id, busy.id)
    assert info.value.message == "The document is being processed!"

    ready = make_document(db_session, tenant_a)
    with pytest.raises(service.DocumentNotFoundError):
        service.delete_document(db_session, tenant_b.institution.id, ready.id)
    assert fake_storage.deleted == []
