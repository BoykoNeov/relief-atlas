"""Trial (option 2): build a ~400 m elevation grid of the northern Maghreb from Copernicus GLO-90.

Reads each 1-degree COG tile at reduced resolution (uses the file's overviews), mosaics in degrees,
then warps to the Atlas LAEA (lat_0=32 lon_0=-1) at 400 m. Sea-only tiles do not exist upstream.
Output: dem_laea.tif (float32, nodata -9999) in this folder.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import Resampling, calculate_default_transform, reproject

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "3")

HERE = Path(__file__).parent
W, S, E, N = -10, 29, 11, 38
PX = 240  # cells per degree in the mosaic (15 arcsec)
LAEA = "+proj=laea +lat_0=32 +lon_0=-1 +datum=WGS84 +units=m"
RES = 400.0


def url(lat, lon):
    ns = f"N{lat:02d}" if lat >= 0 else f"S{-lat:02d}"
    ew = f"E{lon:03d}" if lon >= 0 else f"W{-lon:03d}"
    name = f"Copernicus_DSM_COG_30_{ns}_00_{ew}_00_DEM"
    return f"/vsicurl/https://copernicus-dem-90m.s3.amazonaws.com/{name}/{name}.tif"


def read_tile(lat, lon):
    try:
        with rasterio.open(url(lat, lon)) as src:
            return lat, lon, src.read(1, out_shape=(PX, PX), resampling=Resampling.average).astype("float32")
    except rasterio.errors.RasterioIOError:
        return lat, lon, None


def main():
    mosaic = np.full(((N - S) * PX, (E - W) * PX), -9999, dtype="float32")
    jobs = [(lat, lon) for lat in range(S, N) for lon in range(W, E)]
    got = 0
    with ThreadPoolExecutor(16) as ex:
        for lat, lon, a in ex.map(lambda j: read_tile(*j), jobs):
            if a is None:
                continue
            got += 1
            r0 = (N - 1 - lat) * PX
            c0 = (lon - W) * PX
            mosaic[r0:r0 + PX, c0:c0 + PX] = a
    print(f"{got} of {len(jobs)} tiles exist")
    src_t = from_origin(W, N, 1 / PX, 1 / PX)
    dst_t, w, h = calculate_default_transform("EPSG:4326", LAEA, mosaic.shape[1], mosaic.shape[0],
                                              W, S, E, N, resolution=RES)
    out = np.full((h, w), -9999, dtype="float32")
    reproject(mosaic, out, src_transform=src_t, src_crs="EPSG:4326", src_nodata=-9999,
              dst_transform=dst_t, dst_crs=LAEA, dst_nodata=-9999, resampling=Resampling.bilinear)
    prof = dict(driver="GTiff", width=w, height=h, count=1, dtype="float32", crs=LAEA, transform=dst_t,
                nodata=-9999, compress="deflate")
    with rasterio.open(HERE / "dem_laea.tif", "w", **prof) as dst:
        dst.write(out, 1)
    print("wrote", HERE / "dem_laea.tif", out.shape)


if __name__ == "__main__":
    main()
