"""Raster-only synthetic phone scans. Original PDFs and truth stay read-only."""
from io import BytesIO
import cv2
import numpy as np
from PIL import Image
import pypdfium2
from pathlib import Path

# Fixed before recognition. Physical corner shifts and lighting amplitudes are
# fractions of page size/intensity; each page gets an independent signed tilt.
LEVELS = {'weak': dict(dpi=300, angle=.7, perspective=.006, shade=.08, blur=.20, jpeg=90),
          'medium': dict(dpi=220, angle=1.6, perspective=.016, shade=.18, blur=.45, jpeg=76),
          'strong': dict(dpi=150, angle=3., perspective=.035, shade=.32, blur=.75, jpeg=52)}


def degrade(image, settings, seed):
    rng = np.random.default_rng(seed)
    gray = np.asarray(image.convert('L'))
    h, w = gray.shape
    # Visible paper boundary on a dark camera background, with safe margins.
    pad = int(max(h, w)*.07)
    src = np.float32([[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]])
    centre = np.array([w/2, h/2])
    angle = np.deg2rad(settings['angle'] * (-1 if seed % 2 else 1))
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    dst = (src-centre) @ rotation.T + centre + pad
    dst += rng.uniform(-1, 1, (4, 2))*min(h, w)*settings['perspective']
    matrix = cv2.getPerspectiveTransform(src, dst.astype(np.float32))
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    lighting = 1-settings['shade']*(.5*xx/w + .5*np.exp(-((xx/w-.2)**2+(yy/h-.6)**2)/.12))
    # A separate edge shadow, beyond smooth uneven illumination.
    lighting -= settings['shade']*.3*np.exp(-xx/(w*.035))
    lit = np.clip(gray*lighting, 0, 255).astype(np.uint8)
    warped = cv2.warpPerspective(lit, matrix, (w+2*pad, h+2*pad), borderValue=90)
    warped = cv2.GaussianBlur(warped, (0, 0), settings['blur'])
    out = BytesIO()
    Image.fromarray(warped).save(out, format='JPEG', quality=settings['jpeg'])
    out.seek(0)
    return Image.open(out).convert('RGB'), matrix.tolist()


def raster_pdf(source, target, strength, seed=1300):
    images = []
    geometry = []
    settings = LEVELS[strength]
    with pypdfium2.PdfDocument(source) as document:
        for index in range(len(document)):
            page = document[index]
            bitmap = page.render(scale=settings['dpi']/72)
            image, matrix = degrade(bitmap.to_pil(), settings, seed+index)
            images.append(image)
            geometry.append(dict(page=index+1, source_size=page.get_size(), matrix=matrix,
                                 pixels=image.size, seed=seed+index))
            bitmap.close()
            page.close()
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(target, 'PDF', save_all=True, append_images=images[1:], resolution=settings['dpi'])
    for image in images:
        image.close()
    return geometry
