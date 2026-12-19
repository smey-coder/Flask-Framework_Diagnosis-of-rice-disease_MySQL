import os
import sys
import types
import unittest
from unittest.mock import patch

from flask import Flask

from app.models.symptoms import SymptomsTable
from app.routes.symptom_routes import _filtered_symptoms, export_csv, export_pdf
from extensions import db


PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))


class SymptomExportTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(
            __name__,
            template_folder=os.path.join(PROJECT_ROOT, "app", "templates"),
        )
        self.app.config.update(
            TESTING=True,
            SECRET_KEY="test-secret",
            SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(self.app)

        with self.app.app_context():
            db.create_all()
            db.session.add_all(
                [
                    SymptomsTable(
                        name_kh="ស្លឹកឈរលឿង",
                        name_eng="Yellow leaf",
                        symptom_group="Leaf",
                        description="Active leaf symptom",
                        is_active=True,
                    ),
                    SymptomsTable(
                        name_kh="ឬសខូច",
                        name_eng="Root rot",
                        symptom_group="Root",
                        description="Inactive root symptom",
                        is_active=False,
                    ),
                ]
            )
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def test_exports_apply_current_filter_parameters(self):
        with self.app.test_request_context(
            "/symptoms/export/csv?q=Yellow&group=Leaf&status=active"
        ):
            symptoms, filters = _filtered_symptoms()

        self.assertEqual([symptom.name_eng for symptom in symptoms], ["Yellow leaf"])
        self.assertEqual(
            filters,
            {"q": "Yellow", "group": "Leaf", "status": "active"},
        )

    def test_csv_export_contains_bom_and_filtered_rows(self):
        with self.app.test_request_context(
            "/symptoms/export/csv?symptom_name=Yellow&symptom_group=Leaf&is_active=active"
        ):
            response = export_csv.__wrapped__.__wrapped__.__wrapped__()

        body = response.get_data(as_text=True)
        self.assertTrue(body.startswith("\ufeff"))
        self.assertIn("Yellow leaf", body)
        self.assertNotIn("Root rot", body)
        self.assertEqual(response.mimetype, "text/csv")

    def test_pdf_export_returns_generated_pdf(self):
        class FakeHTML:
            def __init__(self, string, base_url):
                self.string = string
                self.base_url = base_url

            def write_pdf(self):
                return b"%PDF-1.7 test"

        fake_weasyprint = types.SimpleNamespace(HTML=FakeHTML)
        with patch.dict(sys.modules, {"weasyprint": fake_weasyprint}):
            with self.app.test_request_context(
                "/symptoms/export/pdf?q=Yellow&group=Leaf&status=active"
            ):
                response = export_pdf.__wrapped__.__wrapped__.__wrapped__()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertEqual(response.get_data(), b"%PDF-1.7 test")


if __name__ == "__main__":
    unittest.main()
