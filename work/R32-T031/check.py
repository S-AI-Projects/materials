import os
import sys
import unittest
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

# Locate the project directories
ROOT = Path(__file__).resolve().parents[2] / "python-microservices-with-grpc"
MARKETPLACE_DIR = ROOT / "marketplace"

# Make generated protobuf modules accessible
sys.path.insert(0, str(MARKETPLACE_DIR))

# Import marketplace.py from the project root
os.chdir(ROOT)

spec = importlib.util.spec_from_file_location(
    "marketplace_app",
    MARKETPLACE_DIR / "marketplace.py"
)

marketplace_app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(marketplace_app)



class TestRenderHomepage(unittest.TestCase):

    def check_recommendations(self, expected_recommendations):
        response = SimpleNamespace(
            recommendations=expected_recommendations
        )

        with patch.object(
            marketplace_app.recommendations_client,
            "Recommend",
            return_value=response
        ) as recommend_mock:

            with patch.object(
                marketplace_app,
                "render_template",
                return_value="homepage HTML"
            ) as template_mock:

                result = marketplace_app.render_homepage()

                recommend_mock.assert_called_once()

                request = recommend_mock.call_args.args[0]

                self.assertEqual(request.user_id, 1)
                self.assertEqual(
                    request.category,
                    marketplace_app.BookCategory.MYSTERY
                )
                self.assertEqual(request.max_results, 3)

                template_mock.assert_called_once_with(
                    "homepage.html",
                    recommendations=expected_recommendations
                )

                self.assertEqual(result, "homepage HTML")

    def test_smallest_valid_case(self):
        self.check_recommendations(["Book A"])

    def test_ordinary_case(self):
        self.check_recommendations([
            "Book A",
            "Book B",
            "Book C"
        ])

    def test_repeated_value_case(self):
        self.check_recommendations([
            "Book A",
            "Book A",
            "Book A"
        ])


if __name__ == "__main__":
    unittest.main(verbosity=2)
