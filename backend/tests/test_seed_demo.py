"""The seed scripts: demo accounts and data for the judges, and the platform administrator.

Both scripts take every secret from the environment and are safe to run again.
"""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.admin.models import Admin
from app.modules.billing.models import Country
from app.modules.institutions.enums import InstitutionStatus, MembershipRole
from app.modules.institutions.models import Institution, InstitutionMembership
from app.modules.messaging.models import Contact, Group, GroupMember
from app.modules.users import service as users_service
from app.modules.users.models import User
from scripts import seed_demo as demo
from scripts import seed_super_admin
from scripts.seed_env import MissingEnvironmentError, require_env
from scripts.seed_super_admin import WeakPasswordError, create_super_admin

PASSWORDS = {
    "health": "Health@Pass1",
    "agriculture": "Agri@Pass1",
    "education": "Educ@Pass1",
}
ENVIRONMENT = {
    "DEMO_PLATFORM_ADMIN_NAME": "Demo Platform Admin",
    "DEMO_PLATFORM_ADMIN_EMAIL": "Platform@Demo.Test",
    "DEMO_PLATFORM_ADMIN_PASSWORD": "Plat@Pass1",
    "DEMO_HEALTH_PASSWORD": PASSWORDS["health"],
    "DEMO_AGRICULTURE_PASSWORD": PASSWORDS["agriculture"],
    "DEMO_EDUCATION_PASSWORD": PASSWORDS["education"],
}
INSTITUTION_EMAILS = [
    demo_item.email(role)
    for demo_item in demo.DEMO_INSTITUTIONS
    for role in ("admin", "operator1", "operator2")
]
EMAILS = ["platform@demo.test", *INSTITUTION_EMAILS]


@pytest.fixture
def settings() -> demo.DemoSettings:
    return demo.load_settings(ENVIRONMENT)


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _institution(db: Session, spec: demo.DemoInstitution) -> Institution:
    return db.scalars(select(Institution).where(Institution.name == spec.name)).one()


class TestEnvironment:
    def test_every_variable_is_required_and_reported_by_name_only(self):
        environment = {**ENVIRONMENT, "DEMO_EDUCATION_PASSWORD": "", "DEMO_HEALTH_PASSWORD": "  "}
        del environment["DEMO_PLATFORM_ADMIN_NAME"]

        with pytest.raises(MissingEnvironmentError) as caught:
            demo.load_settings(environment)

        assert sorted(caught.value.names) == [
            "DEMO_EDUCATION_PASSWORD",
            "DEMO_HEALTH_PASSWORD",
            "DEMO_PLATFORM_ADMIN_NAME",
        ]
        message = str(caught.value)
        assert "Plat@Pass1" not in message and PASSWORDS["agriculture"] not in message

    def test_the_institutions_are_different_and_the_emails_are_fictitious(self):
        specs = demo.DEMO_INSTITUTIONS
        assert len(specs) == 3
        for field_name in ("key", "name", "group_name", "user_contact"):
            assert len({getattr(spec, field_name) for spec in specs}) == 3, field_name
        phones = [row["phone"] for spec in specs for row in spec.contacts]
        assert len(phones) == len(set(phones))
        assert all(email.endswith("@kiola.demo") for email in INSTITUTION_EMAILS)

    def test_emails_are_lower_cased_and_values_trimmed(self):
        settings = demo.load_settings({**ENVIRONMENT, "DEMO_PLATFORM_ADMIN_NAME": "  Root  "})
        assert settings.platform_admin.email == "platform@demo.test"
        assert settings.platform_admin.name == "Root"

    def test_an_institution_has_one_admin_and_two_operators_with_one_password(self, settings):
        for item in settings.institutions:
            assert len(item.operators) == 2
            assert {account.password for account in item.accounts} == {
                PASSWORDS[item.institution.key]
            }
            assert len({account.email for account in item.accounts}) == 3

    def test_a_password_is_never_shown_by_repr(self, settings):
        assert "Plat@Pass1" not in repr(settings)
        for password in PASSWORDS.values():
            assert password not in repr(settings)

    def test_require_env_returns_the_values(self):
        assert require_env(["A", "B"], {"A": " 1 ", "B": "2"}) == {"A": "1", "B": "2"}


class TestSeedDemo:
    def test_the_first_run_creates_the_accounts_and_the_data(self, db_session, settings):
        report = demo.seed_demo(db_session, settings)

        users = db_session.scalars(select(User).where(User.email.in_(EMAILS))).all()
        assert sorted(u.email for u in users) == sorted(EMAILS)
        assert all(u.is_verified and u.is_active for u in users)

        admins = db_session.scalars(select(Admin)).all()
        assert [a.user.email for a in admins if a.user.email in EMAILS] == ["platform@demo.test"]

        for spec in demo.DEMO_INSTITUTIONS:
            institution = _institution(db_session, spec)
            assert institution.status == InstitutionStatus.APPROVED
            roles = {
                row.user.email: row.role
                for row in db_session.scalars(
                    select(InstitutionMembership).where(
                        InstitutionMembership.institution_id == institution.id
                    )
                )
            }
            assert roles == {
                spec.email("admin"): MembershipRole.ADMIN,
                spec.email("operator1"): MembershipRole.OPERATOR,
                spec.email("operator2"): MembershipRole.OPERATOR,
            }

            group = db_session.scalars(
                select(Group).where(
                    Group.institution_id == institution.id, Group.name == spec.group_name
                )
            ).one()
            assert group.sender_address is not None and group.sender_address.startswith("+9991")
            members = db_session.scalars(
                select(GroupMember).where(
                    GroupMember.group_id == group.id, GroupMember.is_active.is_(True)
                )
            ).all()
            assert len(members) == len(spec.contacts)

            names = {
                g.name
                for g in db_session.scalars(
                    select(Group).where(Group.institution_id == institution.id)
                )
            }
            # Its own group and the SMS simulator, and nothing of another institution.
            assert names == {spec.group_name, "Group Test 1", "Group Test 2"}

        assert db_session.scalar(select(Country).where(Country.code == "MZ")) is not None
        assert any(line.startswith("created") for line in report.lines())

    def test_each_institution_holds_only_its_own_contacts(self, db_session, settings):
        demo.seed_demo(db_session, settings)

        for spec in demo.DEMO_INSTITUTIONS:
            institution = _institution(db_session, spec)
            phones = {
                phone
                for phone in db_session.scalars(
                    select(Contact.phone).where(Contact.institution_id == institution.id)
                )
                if not phone.startswith("+999")  # the Test Kit contacts
            }
            assert phones == {row["phone"] for row in spec.contacts}, spec.key

    def test_running_it_again_creates_nothing_and_keeps_the_passwords(self, db_session, settings):
        demo.seed_demo(db_session, settings)
        hashes = {u.email: u.password_hash for u in db_session.scalars(select(User))}
        models = (User, Institution, Country, Group, Contact, GroupMember, InstitutionMembership)
        counts = {m: _count(db_session, m) for m in models}

        second = demo.seed_demo(db_session, settings)

        assert {m: _count(db_session, m) for m in counts} == counts
        assert {u.email: u.password_hash for u in db_session.scalars(select(User))} == hashes
        assert second.created == []

    def test_an_existing_account_keeps_its_password_even_if_the_environment_changes(
        self, db_session, settings
    ):
        demo.seed_demo(db_session, settings)
        changed = demo.load_settings({**ENVIRONMENT, "DEMO_AGRICULTURE_PASSWORD": "Other@Pass9"})

        demo.seed_demo(db_session, changed)

        operator = db_session.scalars(
            select(User).where(User.email == "agriculture.operator2@kiola.demo")
        ).one()
        assert users_service.verify_password(PASSWORDS["agriculture"], operator.password_hash)
        assert not users_service.verify_password("Other@Pass9", operator.password_hash)

    def test_a_missing_operator_is_created_without_touching_the_others(self, db_session, settings):
        demo.seed_demo(db_session, settings)
        missing = db_session.scalars(
            select(User).where(User.email == "education.operator2@kiola.demo")
        ).one()
        db_session.query(InstitutionMembership).filter_by(user_id=missing.id).delete()
        db_session.delete(missing)
        db_session.commit()
        kept = {u.email: u.password_hash for u in db_session.scalars(select(User))}

        report = demo.seed_demo(db_session, settings)

        assert report.created == ["operator education.operator2@kiola.demo"]
        after = {u.email: u.password_hash for u in db_session.scalars(select(User))}
        assert {email: after[email] for email in kept} == kept

    def test_every_demo_account_can_sign_in(self, db_session, settings):
        demo.seed_demo(db_session, settings)

        for account in settings.accounts:
            user, failure = users_service.authenticate_user(
                db_session, account.email, account.password
            )
            assert failure is None, account.email
            assert user is not None
            assert users_service.generate_login_jwt(user) is not None

    def test_a_wrong_password_does_not_sign_in(self, db_session, settings):
        demo.seed_demo(db_session, settings)
        user, failure = users_service.authenticate_user(
            db_session, "health.operator1@kiola.demo", "wrong@Pass1"
        )
        assert user is None and failure is not None

    def test_a_weak_password_stops_the_run_before_anything_is_written(self, db_session):
        weak = demo.load_settings({**ENVIRONMENT, "DEMO_EDUCATION_PASSWORD": "nospecial1"})
        before = _count(db_session, User)

        with pytest.raises(WeakPasswordError):
            demo.seed_demo(db_session, weak)

        assert _count(db_session, User) == before

    def test_the_report_never_holds_a_password(self, db_session, settings):
        report = demo.seed_demo(db_session, settings)
        text = "\n".join(report.lines())
        for password in ("Plat@Pass1", *PASSWORDS.values()):
            assert password not in text

    def test_an_existing_email_that_is_not_an_administrator_stops_with_a_clear_message(
        self, db_session, settings
    ):
        create_super_admin(db_session, "Someone", "health.admin@kiola.demo", "Some@Pass1")

        with pytest.raises(RuntimeError, match="not the administrator of an institution"):
            demo.seed_demo(db_session, settings)

class TestSeedSuperAdmin:
    def test_creates_the_platform_admin_once(self, db_session):
        assert create_super_admin(db_session, "Root", "Root@Example.Test", "Root@Pass1") is True
        assert create_super_admin(db_session, "Root", "root@example.test", "Another@Pass2") is False

        user = db_session.scalars(select(User).where(User.email == "root@example.test")).one()
        assert users_service.verify_password("Root@Pass1", user.password_hash)
        assert user.admin is not None

    def test_refuses_a_password_the_form_would_refuse(self, db_session):
        with pytest.raises(WeakPasswordError):
            create_super_admin(db_session, "Root", "root2@example.test", "short")

    def test_main_reports_the_missing_variables_and_writes_nothing(self, monkeypatch, capsys):
        for name in seed_super_admin.ENV_NAMES:
            monkeypatch.delenv(name, raising=False)

        assert seed_super_admin.main() == 1

        output = capsys.readouterr().out
        assert "SUPER_ADMIN_EMAIL" in output and "SUPER_ADMIN_PASSWORD" in output

    def test_the_scripts_hold_no_personal_data(self):
        from pathlib import Path

        scripts = Path(__file__).resolve().parent.parent / "scripts"
        for path in scripts.glob("seed_*.py"):
            code = path.read_text(encoding="utf-8")
            assert "@gmail.com" not in code, path.name
            assert "ferraotarcizio" not in code, path.name
            assert "123@456" not in code, path.name
