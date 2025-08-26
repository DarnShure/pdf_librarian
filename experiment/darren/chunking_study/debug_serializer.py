
# Setup
import pdfplumber
import pathlib
import logging
# Include to exclude the Cropbox missing warnings.
logging.getLogger('pdfminer.pdfpage').setLevel(logging.CRITICAL)
from reader.text import TdlrfbSerializeStrategy

doc = pdfplumber.open('primary_sources/精準定位 MTAN001-A.pdf')
p = TdlrfbSerializeStrategy()
_p =  doc.pages[6].dedupe_chars()
_p.find_tables()

_i = _p.to_image(resolution=200)
_i.draw_rects(_p.rects)
# _i.debug_tablefinder()
_i.show()


my_page = p.serialize(_p)
print(my_page.extract_text())