#!/usr/bin/env python3
"""Prepare the satellite earth texture asset for map3d_mode.py.

Source (download once, ~26 MB, no login):
  NASA Earth Observatory, Blue Marble: Next Generation w/ Topography and
  Bathymetry, July 2004 (MODIS/Terra true-colour composite, cloud-free,
  shaded-relief topography + ocean bathymetry baked in by NASA)
  https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography-bathymetry/july/world.topo.bathy.200407.3x21600x10800.jpg
  Product page:
  https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry/
  Source SHA-256 (verified 2026-12-26):
  d225f1f35a6448a4d1d8f6de6e48f3433e470085b70a35800e64f384f269a7b0

Licence: NASA content is generally not copyrighted in the United States;
NASA Earthdata states unmarked NASA-led mission data are CC0 and asks
that NASA be acknowledged, with no implied endorsement and no NASA
insignia. Blue Marble page: 'Anyone using or republishing Blue Marble:
Next Generation please credit "NASA Earth Observatory."'
Bathymetry in the composite uses GEBCO data (NASA credit line: imagery
by Jesse Allen, NASA Earth Observatory, using data from the General
Bathymetric Chart of the Oceans produced by the British Oceanographic
Data Centre); GEBCO terms place its grid in the public domain for
commercial use with source acknowledgement. See assets/CREDITS.md.

Usage: python3 prepare_satellite_texture.py world.topo.bathy...jpg
Writes assets/earth-nasa-blue-marble-topo-8192.jpg (8192x4096).
Only resizing + mild sharpening; colours are NASA's, unchanged in hue.
"""
import os, sys
from PIL import Image, ImageFilter

Image.MAX_IMAGE_PIXELS = None
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets",
                   "earth-nasa-blue-marble-topo-8192.jpg")


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    im = Image.open(sys.argv[1]).convert("RGB")
    if im.size[0] != 2 * im.size[1]:
        print(f"expected 2:1 equirectangular, got {im.size}")
        return 1
    im = im.resize((8192, 4096), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(radius=2.2, percent=68,
                                           threshold=2))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    im.save(OUT, quality=90, subsampling=1)
    print(f"wrote {OUT} {os.path.getsize(OUT)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
