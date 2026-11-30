"""Builders for the rag_infra tests: tenants, documents, chunks, vectors and tiny PDFs."""
import random
import uuid
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.modules.billing.models import Country
from app.modules.institutions.enums import InstitutionStatus, InstitutionType
from app.modules.institutions.models import Institution
from app.modules.messaging.enums import GroupStatus
from app.modules.messaging.models import Group
from app.modules.rag_infra.enums import DocumentStatus
from app.modules.rag_infra.lexical import terms_of, tokenize
from app.modules.rag_infra.models import (
    VECTOR_DIMENSIONS,
    Document,
    DocumentChunk,
    DocumentChunkTerm,
)
from app.modules.users.models import User

DIM = VECTOR_DIMENSIONS


def make_tenant(db: Session, group_names: tuple[str, ...] = ("Group A",)) -> SimpleNamespace:
    """One institution with one user and the named groups.

    Factories commit (as production data is), because the code under test rolls back on errors.
    The per-test outer transaction is still rolled back at teardown.
    """
    country = Country(name="Testland", code="TL", currency_name="Test", currency_code="TST")
    db.add(country)
    db.commit()
    institution = Institution(
        name=f"Institution {uuid.uuid4().hex[:6]}",
        type=InstitutionType.NGO,
        country_id=country.id,
        status=InstitutionStatus.APPROVED,
    )
    user = User(
        full_name="Test User",
        email=f"{uuid.uuid4().hex}@example.com",
        password_hash="x",
        is_verified=True,
    )
    db.add_all([institution, user])
    db.commit()
    groups = [
        Group(institution_id=institution.id, name=name, created_by=user.id)
        for name in group_names
    ]
    db.add_all(groups)
    db.commit()
    return SimpleNamespace(institution=institution, user=user, groups=groups, group=groups[0])


def make_document(
    db: Session,
    tenant: SimpleNamespace,
    *,
    group: Group | None = None,
    status: DocumentStatus = DocumentStatus.READY,
    filename: str = "doc.pdf",
    chunk_count: int = 0,
    processed_chunks: int = 0,
) -> Document:
    group = group or tenant.group
    document_id = uuid.uuid4()
    document = Document(
        id=document_id,
        institution_id=tenant.institution.id,
        group_id=group.id,
        filename=filename,
        size_bytes=10,
        sha256=uuid.uuid4().hex + uuid.uuid4().hex,
        storage_key=f"documents/{tenant.institution.id}/{group.id}/{document_id}.pdf",
        status=status,
        chunk_count=chunk_count,
        processed_chunks=processed_chunks,
        embedding_model="test-model",
        created_by=tenant.user.id,
    )
    db.add(document)
    db.commit()
    return document


def make_chunk(
    db: Session, document: Document, index: int, content: str, vector: list[float]
) -> DocumentChunk:
    chunk = DocumentChunk(
        document_id=document.id,
        institution_id=document.institution_id,
        group_id=document.group_id,
        chunk_index=index,
        content=content,
        token_count=len(tokenize(content)),
        embedding=vector,
    )
    db.add(chunk)
    db.flush()
    db.add_all(
        DocumentChunkTerm(
            chunk_id=chunk.id,
            institution_id=chunk.institution_id,
            group_id=chunk.group_id,
            term=term,
            tf=count,
        )
        for term, count in terms_of(content).items()
    )
    db.commit()
    return chunk


def axis(index: int) -> list[float]:
    """Unit vector on one axis. Two different axes have cosine similarity 0."""
    vector = [0.0] * DIM
    vector[index] = 1.0
    return vector


def blend(weight: float) -> list[float]:
    """Unit vector whose cosine similarity with `axis(0)` is exactly `weight` (0 to 1)."""
    vector = [0.0] * DIM
    vector[0] = weight
    vector[1] = (1.0 - weight * weight) ** 0.5
    return vector


def fake_embed(texts: list[str]) -> list[list[float]]:
    """Deterministic stand-in for the model: a unit vector seeded by the text."""
    vectors = []
    for text in texts:
        rng = random.Random(text)
        raw = [rng.uniform(-1, 1) for _ in range(DIM)]
        norm = sum(value * value for value in raw) ** 0.5
        vectors.append([value / norm for value in raw])
    return vectors


def make_pdf(pages: list[list[str]]) -> bytes:
    """A minimal valid PDF with the given lines of text on each page (Latin-1 text only)."""
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    page_ids = [4 + 2 * i for i in range(len(pages))]
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for index, lines in enumerate(pages):
        body = ["BT", "/F1 11 Tf", "50 780 Td", "16 TL"]
        for line in lines:
            safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            body.append(f"({safe}) Tj T*")
        body.append("ET")
        stream = "\n".join(body).encode("latin-1")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {5 + 2 * index} 0 R "
            f"/Resources << /Font << /F1 3 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    )
    return bytes(out)


def sentence_lines(count: int) -> list[str]:
    """`count` distinct lines of prose, enough to produce several chunks."""
    return [
        f"Line {i}: the farmer plants the cashew seedlings at the start of the rainy season "
        f"and waters them after planting, then records the date in the cooperative book."
        for i in range(count)
    ]


__all__ = [
    "GroupStatus",
    "axis",
    "blend",
    "fake_embed",
    "make_chunk",
    "make_document",
    "make_pdf",
    "make_tenant",
    "sentence_lines",
]
