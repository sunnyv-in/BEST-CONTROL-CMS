import unittest
from app.services.theme_library import current_colors, change_library, theme_library, validate_colors
from app.services.website_settings import DEFAULTS

class ThemeLibraryTests(unittest.TestCase):
    def test_save_apply_delete_preserves_content(self):
        initial=dict(DEFAULTS,hero_title="Custom heading",clients="Approved company")
        colors=current_colors(dict(DEFAULTS,theme="navy"))
        saved=change_library(initial,"save",dict(colors,theme_name="Navy custom"))
        self.assertEqual(saved["theme"],"custom")
        self.assertEqual(saved["hero_title"],"Custom heading")
        self.assertEqual(saved["clients"],"Approved company")
        item=theme_library(saved)[0]
        self.assertEqual(item["colors"],colors)
        with self.assertRaises(ValueError):
            change_library(saved,"save",dict(colors,theme_name="NAVY CUSTOM"))
        other=change_library(saved,"apply",{"theme_id":item["id"]})
        self.assertEqual(current_colors(other),colors)
        deleted=change_library(other,"delete",{"theme_id":item["id"]})
        self.assertEqual(theme_library(deleted),[])
        self.assertEqual(current_colors(deleted),colors)
        self.assertNotIn("custom_themes",initial)

    def test_validation_and_unknown_theme(self):
        colors=current_colors(DEFAULTS)
        for bad in (dict(colors,accent_color="#ffffff"),dict(colors,navbar_color="red;display:none"),dict(colors,background_color="#000000"),dict(colors,footer_color="#ffffff")):
            with self.assertRaises(ValueError):
                validate_colors(bad)
        with self.assertRaises(ValueError):
            change_library(DEFAULTS,"apply",{"theme_id":"unknown"})
