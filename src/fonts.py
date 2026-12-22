"""The narrow bold face of the street signs."""
from pathlib import Path

from PIL import ImageFont

FONTS = Path('C:/Windows/Fonts')


def narrow(size):
    path = FONTS/'ARIALNB.TTF'
    if path.is_file():
        return ImageFont.truetype(str(path), size)
    # Arial Narrow comes with Office. Arial Bold at 82 % sets lines as wide.
    return ImageFont.truetype(str(FONTS/'arialbd.ttf'), round(size*.82))
