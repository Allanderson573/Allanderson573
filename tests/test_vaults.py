import unittest
from vaults import VAULT_TYPES, MAX_VAULTS

class VaultRulesTests(unittest.TestCase):
    def test_vault_categories(self):
        self.assertEqual(set(VAULT_TYPES), {"standard","reinforced","enchanted"})
        self.assertEqual(MAX_VAULTS,3)
    def test_each_category_has_security_description(self):
        for vault in VAULT_TYPES.values():
            self.assertTrue(vault["title"])
            self.assertTrue(vault["security"])

if __name__ == "__main__":
    unittest.main()
