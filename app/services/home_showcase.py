"""Select real cut-out catalogue photos, without editing original uploads."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

@lru_cache(maxsize=512)
def _transparent_photo(path, size, modified_ns):
    try:
        with Image.open(path) as image:
            if image.width * image.height > 25_000_000 or getattr(image, "n_frames", 1) != 1:
                return False
            if "A" not in image.getbands() and "transparency" not in image.info:
                return False
            alpha = image.convert("RGBA").getchannel("A")
            alpha.thumbnail((160,160))
            w,h=alpha.size
            if min(w,h)<4:
                return False
            pixels=alpha.load()
            # Reject fully opaque white rectangles, fake alpha channels and empty images.
            corners=[pixels[x,y] for x,y in ((0,0),(w-1,0),(0,h-1),(w-1,h-1))]
            border=[pixels[x,y] for x in range(w) for y in (0,h-1)]
            border.extend(pixels[x,y] for y in range(1,h-1) for x in (0,w-1))
            hist=alpha.histogram()
            return (sum(v<32 for v in corners)>=3
                    and sum(v<32 for v in border)>=len(border)*0.65
                    and sum(hist[:32])>=w*h*0.08
                    and sum(hist[224:])>=w*h*0.02)
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return False

def transparent_photo(path):
    path=Path(path)
    try:
        if path.is_symlink() or not path.is_file():
            return False
        stat=path.stat()
        return 0<stat.st_size<=20*1024*1024 and _transparent_photo(str(path.resolve()),stat.st_size,stat.st_mtime_ns)
    except OSError:
        return False

def showcase_image(product, root):
    """Primary transparent photo first, then other eligible gallery photos."""
    root=Path(root).resolve()
    for image in sorted(product.gallery,key=lambda item:not item.is_primary):
        name=image.image
        if not name or name!=secure_filename(name):
            continue
        path=root/name
        if transparent_photo(path):
            return image
    return None

def select_showcase(products, root, selected=(), limit=6):
    """Respect explicit selection; never silently substitute unrelated products."""
    chosen=set(selected or ())
    result=[]
    for product in products:
        if chosen and product.id not in chosen:
            continue
        image=showcase_image(product,root)
        if image:
            result.append((product,image))
            if len(result)>=limit:
                break
    return result
