from scripts.round12_common import *
from scripts import round12_browser as ui
from scripts import round10_ui as full
from scripts import round10_calibration_ui as cal
full.ui=ui
ui.OUT=OUT;ui.MEDIA=MEDIA;full.OUT=OUT;cal.OUT=OUT
with ui.Session(8812) as s:
    ui.core(s);ui.extra(s);full.natural(s)
