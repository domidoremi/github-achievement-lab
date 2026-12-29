import re
import unittest

from achievement_lab.catalog import (
    CATALOG, KINDS, catalog_document, find_achievement, render_detail, render_plan,
)


class CatalogTests(unittest.TestCase):
    def test_catalog_has_unique_safe_identifiers_and_valid_paths(self):
        slugs = [item.slug for item in CATALOG]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertTrue(CATALOG)
        for item in CATALOG:
            with self.subTest(slug=item.slug):
                self.assertRegex(item.slug, re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$"))
                self.assertIn(item.kind, KINDS)
                self.assertTrue(item.community_hint)
                self.assertTrue(item.next_step)

    def test_catalog_exposes_provenance_and_no_official_guarantee(self):
        document = catalog_document()
        self.assertIn("不是官方", document["eligibility_note"])
        self.assertTrue(document["sources"]["official"].startswith("https://docs.github.com/"))
        self.assertTrue(document["sources"]["community"].startswith("https://github.com/"))
        self.assertEqual(len(CATALOG), len(document["achievements"]))

    def test_detail_shows_path_observation_and_sources(self):
        detail = render_detail(find_achievement("public-sponsor"))
        self.assertIn("本轮不执行", detail)
        self.assertIn("社区观察", detail)
        self.assertIn("https://docs.github.com/", detail)

    def test_unknown_achievement_is_not_invented(self):
        with self.assertRaises(KeyError):
            find_achievement("imaginary-badge")

    def test_plan_covers_every_path_and_distinguishes_award_from_action(self):
        plan = render_plan()
        for label in KINDS.values():
            self.assertIn(f"## {label}", plan)
        for item in CATALOG:
            self.assertIn(f"**{item.title}**", plan)
        self.assertIn("操作完成不等于徽章已授予", plan)
        self.assertIn("隐藏", plan)
        self.assertIn("停止", plan)


if __name__ == "__main__":
    unittest.main()
