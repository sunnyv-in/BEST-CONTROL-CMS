import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from PIL import Image, ImageDraw
from app.services.home_showcase import transparent_photo, showcase_image, select_showcase

class HomeShowcaseTests(unittest.TestCase):
    def test_only_real_transparent_photos_and_selected_products(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            cutout=Image.new("RGBA",(100,100),(0,0,0,0))
            ImageDraw.Draw(cutout).rectangle((20,20,80,80),fill=(240,180,20,255))
            cutout.save(root/"clean.png")
            Image.new("RGBA",(100,100),"white").save(root/"opaque.png")
            Image.new("RGB",(100,100),"white").save(root/"white.jpg")
            Image.new("RGBA",(100,100),(0,0,0,0)).save(root/"empty.png")
            self.assertTrue(transparent_photo(root/"clean.png"))
            for name in ("opaque.png","white.jpg","empty.png","missing.png"):
                self.assertFalse(transparent_photo(root/name))
            bad=SimpleNamespace(image="opaque.png",is_primary=True)
            good=SimpleNamespace(image="clean.png",is_primary=False)
            p=SimpleNamespace(id=1,gallery=[bad,good])
            other=SimpleNamespace(id=2,gallery=[bad])
            self.assertIs(showcase_image(p,root),good)
            self.assertIsNone(showcase_image(other,root))
            self.assertEqual(select_showcase([p,other],root,[2]),[])
            self.assertEqual(select_showcase([p,other],root),[(p,good)])
            self.assertIsNone(showcase_image(SimpleNamespace(gallery=[SimpleNamespace(image="../clean.png",is_primary=True)]),root))
