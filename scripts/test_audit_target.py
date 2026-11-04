import unittest

from audit_deployment import audit_base_url


class AuditBaseUrlTests(unittest.TestCase):
    def test_accepts_production_hosts(self):
        self.assertEqual(audit_base_url("https://michaelpgoodman.com"), "https://michaelpgoodman.com")
        self.assertEqual(
            audit_base_url("https://www.michaelpgoodman.com/"),
            "https://www.michaelpgoodman.com",
        )

    def test_accepts_project_pages_previews(self):
        self.assertEqual(
            audit_base_url("https://feature-branch.michaelpgoodman-site.pages.dev"),
            "https://feature-branch.michaelpgoodman-site.pages.dev",
        )

    def test_rejects_untrusted_targets(self):
        targets = (
            "http://michaelpgoodman.com",
            "https://attacker.example",
            "https://michaelpgoodman-site.pages.dev.attacker.example",
            "https://user:password@michaelpgoodman.com",
            "https://michaelpgoodman.com:8443",
            "https://michaelpgoodman.com/?target=elsewhere",
            "https://michaelpgoodman.com/#fragment",
        )
        for target in targets:
            with self.subTest(target=target), self.assertRaises(ValueError):
                audit_base_url(target)


if __name__ == "__main__":
    unittest.main()
