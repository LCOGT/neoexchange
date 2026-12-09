"""
NEO exchange: NEO observing portal for Las Cumbres Observatory
Copyright (C) 2016-2019 LCO

catalog_subs.py -- Code to retrieve source detection infomation from FITS catalogs.

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
"""

import logging
import os
from glob import glob

import numpy as np

try:
    from datetime import UTC, datetime, timedelta
except ImportError:
    from datetime import datetime, timedelta, timezone
    UTC = timezone.utc
import random
import re
import time
import warnings
from collections import OrderedDict
from math import cos, degrees, isclose, log, log10, sqrt

import astropy.coordinates as coord
import astropy.units as u
from astropy import __version__ as astropyversion
from astropy.coordinates import Angle
from astropy.io import fits
from astropy.stats import sigma_clipped_stats
from astropy.table import Table
from astropy.utils.exceptions import AstropyDeprecationWarning
from astropy.wcs import WCS, FITSFixedWarning, InvalidTransformError
from astropy.wcs.utils import proj_plane_pixel_scales
from astroquery.vizier import Vizier
from django.db import transaction
from requests.exceptions import ConnectionError, ConnectTimeout, ReadTimeout
from scipy.stats import kurtosis, skew

from astrometrics.ephem_subs import LCOGT_domes_to_site_codes, determine_darkness_times
from astrometrics.time_subs import datetime_to_jyear_tt, mjd_utc2datetime, timeit
from core.models import Block, CatalogSources, Frame, SourceMeasurement
from core.utils import NeoException

warnings.simplefilter('ignore', category = AstropyDeprecationWarning)
logger = logging.getLogger(__name__)

# Comment line in a SExtractor config naming which PHOT_APERTURES entry the zeropoint is fitted to
# (see read_sextractor_apertures())
ZP_APERTURE_MARKER = 'NEOX_ZP_APERTURE'

# Reference epoch (Julian years) of the positions in each Gaia data release
GAIA_CATALOG_EPOCHS = {'GAIA-DR2': 2015.5, 'GAIA-EDR3': 2016.0, 'GAIA-DR3': 2016.0, 'GAIA-DR4': 2017.5}
# Releases fetched from the ESA Gaia archive (not Vizier) and their source tables there
GAIA_ARCHIVE_TABLES = {'GAIA-DR4': 'gaiadr4.gaia_source'}
# ESA Gaia archive columns and the Vizier names that propagate_gaia_positions() reads
GAIA_ARCHIVE_COLUMNS = {'ra': 'RA_ICRS', 'dec': 'DE_ICRS', 'ra_error': 'e_RA_ICRS', 'dec_error': 'e_DE_ICRS',
                        'pmra': 'pmRA', 'pmdec': 'pmDE', 'pmra_error': 'e_pmRA', 'pmdec_error': 'e_pmDE',
                        'phot_g_mean_mag': 'Gmag'}
# Astrometric quality cuts (ADQL) on the reference stars. For DR4 this is the example
# filter of section 4.6.5 of the DR4 documentation plus the unreliable_astrometry flag
# (DR4 astrometric solution paper, sections 4.5 and 7.6), which also leaves only AGIS
# six-parameter solutions as the flag is NULL for the others. astrometric_gof_al
# replaces ruwe as the goodness-of-fit measure in DR4.
GAIA_ARCHIVE_QUALITY_CUTS = {'GAIA-DR4': "pmra IS NOT NULL AND astrometric_gof_al < 8 AND astrometric_sigma5d_max < 5"
                                         " AND unreliable_astrometry = 'false'"}
# Columns requested from Vizier for the Gaia catalogs: the catalog-epoch positions and
# proper motions for propagation to the epoch of observation, and the epoch-2000.0
# positions which cross_match() uses
GAIA_VIZIER_COLUMNS = ['RA_ICRS', 'DE_ICRS', 'e_RA_ICRS', 'e_DE_ICRS', 'pmRA', 'pmDE', 'e_pmRA', 'e_pmDE',
                       'RAJ2000', 'DEJ2000', 'e_RAJ2000', 'e_DEJ2000', 'Gmag', 'e_Gmag', 'Dup']
# Error floor (mas/yr) given to a reference star without a proper motion when propagating
MISSING_PM_ERROR_MAS_YR = 10.0
MAS_PER_DEG = 3.6e6
# Maximum difference (years) between the epoch of a cached reference catalog and the
# epoch of observation for the cache to be reused (3.65 days: < 1 mas at 100 mas/yr)
REFCAT_EPOCH_TOLERANCE = 0.01


def reset_database_connection():
    """Reset the Django DB connection. This will cause Django to reconnect and
    get around the OperationalError: (2006, 'MySQL server has gone away')
    problems from timeouts on long-running processes"""

    from django import db
    db.close_old_connections()


def call_cross_match_and_zeropoint(catfile, std_zeropoint_tolerance=0.1, cat_name="UCAC4",  set_row_limit=10000, rmag_limit="<=15.0"):

    if type(catfile) == str:
        header, table = extract_catalog(catfile)
    else:
        header, table = (catfile[0], catfile[1])

    start = time.time()
    if cat_name in GAIA_ARCHIVE_TABLES:
        get_catalog_table = get_gaia_archive_catalog_table
    else:
        get_catalog_table = get_vizier_catalog_table
    cat_table, cat_name = get_catalog_table(header['field_center_ra'], header['field_center_dec'], header['field_width'], header['field_height'], cat_name, set_row_limit, rmag_limit)
    end = time.time()
    logger.debug("TIME: get_vizier_catalog took {:.1f} seconds".format(end-start))

    start = time.time()
    cross_match_table = cross_match(table, cat_table, cat_name)
    end = time.time()
    logger.debug("TIME: cross_match took {:.1f} seconds".format(end-start))

    # cross_match can be a very slow process (tens of minutes) which can cause
    # the DB connection to time out. If we reset and explicitly close the
    # connection, Django will auto-reconnect.
    reset_database_connection()

    if cross_match_table is not None:
        start = time.time()
        avg_zeropoint, std_zeropoint, count, num_in_calc = get_zeropoint(cross_match_table, std_zeropoint_tolerance)
        end = time.time()
        logger.debug("TIME: get_zeropoint took {:.1f} seconds".format(end-start))
    else:
        avg_zeropoint = -99
        std_zeropoint = 99.0
        count = 0
        num_in_calc = 0

    return header, table, cat_table, cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, cat_name


def get_vizier_catalog_table(ra, dec, set_width, set_height, cat_name="UCAC4", set_row_limit=10000, rmag_limit="<=15.0"):
    """Pulls a catalog from Vizier"""

    # Mapping of NEOx catalog names to Vizier catalogs
    cat_mapping = { "GAIA-DR2" : "I/345/gaia2",
                    "GAIA-EDR3" : "I/350/gaiaedr3",
                    "GAIA-DR3" : "I/355/gaiadr3",
                    "UCAC4" : "I/322A",
                    "PPMXL" : "I/317"
                  }

    # query Vizier on a region of the sky with ra and dec coordinates of a specified catalog
    while set_row_limit < 100000:

        if "UCAC4" in cat_name:
            query_service = Vizier(row_limit=set_row_limit, column_filters={"r2mag": rmag_limit, "r1mag": rmag_limit}, columns=['RAJ2000', 'DEJ2000', 'rmag', 'e_rmag'])
        elif cat_name in GAIA_CATALOG_EPOCHS:
            query_service = Vizier(row_limit=set_row_limit, column_filters={"Gmag": rmag_limit, "Plx": ">0"}, columns=GAIA_VIZIER_COLUMNS)
        else:
            query_service = Vizier(row_limit=set_row_limit, column_filters={"r2mag": rmag_limit, "r1mag": rmag_limit}, columns=['RAJ2000', 'DEJ2000', 'r2mag', 'fl'])

        vizier_servers_list = ['vizier.cfa.harvard.edu', 'vizier.cds.unistra.fr', 'vizier.idia.ac.za', 'vizier.nao.ac.jp', 'vizier.hia.nrc.ca'] # Preferred first: nearest, then the primary, then the CDS-run IDIA mirror; NAO and HIA are less reliable
        query_service.TIMEOUT = 60
        # Work along the mirror list on a connection/timeout error or an empty answer. An empty
        # answer from every mirror is left to the catalog-fallback logic below; only a failure
        # to get any answer at all is an error.
        # (ConnectTimeout is a subclass of ConnectionError, so they can't be told apart by
        # separate except clauses.)
        result = None
        for vizier_server in vizier_servers_list:
            query_service.VIZIER_SERVER = vizier_server
            try:
                result = query_service.query_region(coord.SkyCoord(ra, dec, unit=(u.deg, u.deg), frame='icrs'), width=set_width, height=set_height, catalog=cat_mapping[cat_name])
            except (ConnectTimeout, ReadTimeout, ConnectionError) as e:
                logger.warning("{} querying {}. Trying next server".format(e.__class__.__name__, vizier_server))
                continue
            if result is None or len(result) == 0:
                logger.warning("Empty result from {}. Trying next server".format(vizier_server))
                continue
            break
        if result is None:
            raise ConnectionError("Could not get a response from any Vizier server ({})".format(', '.join(vizier_servers_list)))
        # resulting catalog table
        # if resulting catalog table is empty or the r mag column has only masked values, try the other catalog and redo
        # the query; if the resulting catalog table is still empty, fill the table with zeros
        if cat_name == "UCAC4":
            rmag = 'rmag'
        elif cat_name in GAIA_CATALOG_EPOCHS:
            rmag = 'Gmag'
        else:
            rmag = 'r2mag'
        if (len(result) < 1) or (np.sum(~result[0][rmag].mask) < 1):
            if "PPMXL" in cat_name:
                cat_name = "UCAC4"
                query_service = Vizier(row_limit=set_row_limit, column_filters={"r2mag": rmag_limit, "r1mag": rmag_limit}, columns=['RAJ2000', 'DEJ2000', 'rmag', 'e_rmag'])
                query_service.VIZIER_SERVER = vizier_server
                result = query_service.query_region(coord.SkyCoord(ra, dec, unit=(u.deg, u.deg), frame='icrs'), width=set_width, height=set_height, catalog=cat_mapping[cat_name])
                if len(result) > 0:
                    cat_table = result[0]
                else:
                    zeros_list = [0.0] * 100000
                    zeros_int_list = [0] * 100000
                    cat_table = Table([zeros_list, zeros_list, zeros_list, zeros_int_list, zeros_int_list], names=('RAJ2000', 'DEJ2000', 'rmag', 'flags', 'e_rmag'))
            else:
                cat_name = "PPMXL"
                query_service = Vizier(row_limit=set_row_limit, column_filters={"r2mag": rmag_limit, "r1mag": rmag_limit}, columns=['RAJ2000', 'DEJ2000', 'r2mag', 'fl'])
                query_service.VIZIER_SERVER = vizier_server
                result = query_service.query_region(coord.SkyCoord(ra, dec, unit=(u.deg, u.deg), frame='icrs'), width=set_width, height=set_height, catalog=cat_mapping[cat_name])
                if len(result) > 0:
                    cat_table = result[0]
                else:
                    zeros_list = [0.0] * 100000
                    zeros_int_list = [0] * 100000
                    cat_table = Table([zeros_list, zeros_list, zeros_list, zeros_int_list], names=('RAJ2000', 'DEJ2000', 'r2mag', 'fl'))
        # if the resulting table is neither empty nor missing columns values, set the cat_table
        else:
            cat_table = result[0]

        # if didn't get all of the table, try again with a larger row limit
        if len(cat_table) == set_row_limit:
            set_row_limit += 10000
            if "UCAC4" in cat_name:
                query_service = Vizier(row_limit=set_row_limit, column_filters={"r2mag": rmag_limit, "r1mag": rmag_limit}, columns=['RAJ2000', 'DEJ2000', 'rmag', 'e_rmag'])
            elif cat_name in GAIA_CATALOG_EPOCHS:
                query_service = Vizier(row_limit=set_row_limit, column_filters={"Gmag": rmag_limit, "Plx": ">0"}, columns=GAIA_VIZIER_COLUMNS)
            else:
                query_service = Vizier(row_limit=set_row_limit, column_filters={"r2mag": rmag_limit, "r1mag": rmag_limit}, columns=['RAJ2000', 'DEJ2000', 'r2mag', 'fl'])
            query_service.VIZIER_SERVER = vizier_server
            result = query_service.query_region(coord.SkyCoord(ra, dec, unit=(u.deg, u.deg), frame='icrs'), width=set_width, catalog=cat_mapping[cat_name])

            # resulting catalog table
            cat_table = result[0]
        else:
            break

    return cat_table, cat_name


def get_gaia_archive_catalog_table(ra, dec, set_width, set_height, cat_name="GAIA-DR4", set_row_limit=10000, rmag_limit="<=18.0"):
    """Pulls a Gaia catalog [cat_name] (one of GAIA_ARCHIVE_TABLES) from the ESA
    Gaia archive for the box of <set_width> x <set_height> (e.g. '13.65m')
    centered on <ra, dec> (degrees) with G magnitudes satisfying [rmag_limit]
    (e.g. '<=18.0'). Only stars passing GAIA_ARCHIVE_QUALITY_CUTS are returned.
    The arguments and the returned (table, cat_name) are those of
    get_vizier_catalog_table(), and the table has the Vizier columns and units
    (GAIA_VIZIER_COLUMNS) which propagate_gaia_positions() and cross_match()
    need, with the epoch 2000.0 positions computed here. [set_row_limit] is unused as
    the archive's asynchronous jobs are not truncated.
    A ConnectionError is raised if the archive cannot be reached or the query fails."""

    if cat_name not in GAIA_ARCHIVE_TABLES:
        raise ValueError("{} is not available from the ESA Gaia archive (not one of {})".format(cat_name, ', '.join(GAIA_ARCHIVE_TABLES)))
    mag_match = re.fullmatch(r"\s*(<=|>=|<|>|=)?\s*(-?\d+(?:\.\d*)?)\s*", rmag_limit)
    if mag_match is None:
        raise ValueError("Cannot translate magnitude limit '{}' for the ESA Gaia archive".format(rmag_limit))
    mag_operator = mag_match.group(1) or '='
    mag_value = float(mag_match.group(2))
    half_width = Angle(set_width) / 2.0
    half_height = Angle(set_height) / 2.0

    # CIRCLE regions return in a few seconds where BOX and POLYGON regions hit the archive's
    # 60s timeout, so query the cone that encloses the box and trim to the box afterwards
    radius = np.hypot(half_width.deg, half_height.deg)
    query = ("SELECT {columns}, phot_g_mean_flux, phot_g_mean_flux_error FROM {table}"
             " WHERE 1 = CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {radius:.6f}))"
             " AND phot_g_mean_mag {mag_operator} {mag_value}"
             " AND {quality_cuts}").format(columns=', '.join(GAIA_ARCHIVE_COLUMNS), table=GAIA_ARCHIVE_TABLES[cat_name],
                                           ra=ra, dec=dec, radius=radius, mag_operator=mag_operator, mag_value=mag_value,
                                           quality_cuts=GAIA_ARCHIVE_QUALITY_CUTS[cat_name])
    try:
        # Importing astroquery.gaia contacts the archive, so it is not done at module level
        # where an archive outage could stop this module loading
        from astroquery.gaia import Gaia

        # launch_job() silently truncates the answer at 2000 rows
        result = Gaia.launch_job_async(query).get_results()
    except Exception as e:
        # astroquery raises a SystemError for a job that failed on the server (e.g. a timeout
        # in a very dense field), a requests HTTPError for a rejected query and OSErrors for
        # connection problems
        raise ConnectionError("Could not get {} from the ESA Gaia archive ({}: {}) for a {:.4f} deg radius cone at {:.5f}, {:+.5f}".format(
            cat_name, e.__class__.__name__, e, radius, ra, dec)) from e

    center = coord.SkyCoord(ra, dec, unit=(u.deg, u.deg), frame='icrs')
    stars = coord.SkyCoord(np.asarray(result['ra'], dtype=float), np.asarray(result['dec'], dtype=float), unit=(u.deg, u.deg), frame='icrs')
    ra_offsets, dec_offsets = center.spherical_offsets_to(stars)
    in_box = (np.abs(ra_offsets) <= half_width) & (np.abs(dec_offsets) <= half_height)
    logger.info("%d of %d %s stars in the cone are inside the %s x %s box", int(np.sum(in_box)), len(result), cat_name, set_width, set_height)
    result = result[in_box]

    cat_table = Table()
    for archive_column, vizier_column in GAIA_ARCHIVE_COLUMNS.items():
        cat_table[vizier_column] = result[archive_column]
    # Magnitude error from the flux error alone (no zeropoint uncertainty term)
    cat_table['e_Gmag'] = 2.5 / log(10) * np.ma.asarray(result['phot_g_mean_flux_error'], dtype=float) / np.ma.asarray(result['phot_g_mean_flux'], dtype=float)
    cat_table['e_Gmag'].unit = u.mag
    # The duplicated_source flag is not in the DR4 gaia_source table
    cat_table['Dup'] = np.zeros(len(cat_table), dtype='u1')
    # The archive has no epoch 2000.0 positions: add the ones Vizier adds to its Gaia tables,
    # which cross_match() uses
    j2000_table = propagate_gaia_positions(cat_table, 2000.0, GAIA_CATALOG_EPOCHS[cat_name])
    cat_table['RAJ2000'] = j2000_table['ra']
    cat_table['DEJ2000'] = j2000_table['dec']
    cat_table['e_RAJ2000'] = j2000_table['e_ra'].to(u.mas)
    cat_table['e_DEJ2000'] = j2000_table['e_dec'].to(u.mas)

    return cat_table[GAIA_VIZIER_COLUMNS], cat_name


def cross_match(FITS_table, cat_table, cat_name="UCAC4", cross_match_diff_threshold=0.001):
    """
    Cross matches RA and Dec for sources in two catalog tables. Every source in the shorter length catalog is cross
    matched with a source in the longer length catalog. Cross matches with RA or Dec differences < 0.001 are not
    included in the final output table. Outputs a table of RA, Dec, and r-mag for each cross-matched source.
    """

    ra_min_diff_threshold = 1.0
    dec_min_diff_threshold = 1.0
    ra_min_diff = ra_min_diff_threshold
    dec_min_diff = dec_min_diff_threshold
    dec_cat_1 = 0.0
    dec_cat_2 = 0.0
    ra_cat_1 = 0.0
    ra_cat_2 = 0.0
    rmag_cat_1 = 0.0
    rmag_cat_2 = 0.0
    cross_match_list = []

    if len(FITS_table) >= len(cat_table):
        table_1 = cat_table
        table_2 = FITS_table
        RA_table_2 = table_2['obs_ra']
        Dec_table_2 = table_2['obs_dec']
        rmag_table_2 = table_2['obs_mag']
        flags_table_2 = table_2['flags']
        table1_has_errs = True
        RA_table_1 = table_1['RAJ2000']
        Dec_table_1 = table_1['DEJ2000']
        if "PPMXL" in cat_name:
            rmag_table_1 = table_1['r2mag']
            flags_table_1 = table_1['fl']
            rmag_err_table_1 = table_1['RAJ2000'] * 0  # PPMXL does not have r mag errors, so copy RA table column and turn values all to zeros
        elif "GAIA-DR2" in cat_name:
            rmag_table_1 = table_1['Gmag']
            rmag_err_table_1 = table_1['e_Gmag']
            flags_table_1 = table_1['Dup']
        elif "GAIA-DR3" in cat_name or "GAIA-DR4" in cat_name:
            # Separate from DR2 (for now) in case of switch from Gmag to BPmag
            rmag_table_1 = table_1['Gmag']
            rmag_err_table_1 = table_1['e_Gmag']
            flags_table_1 = table_1['Dup']
        else:
            rmag_table_1 = table_1['rmag']
            flags_table_1 = table_1['RAJ2000'] * 0  # UCAC4 does not have flags, so copy RA table column and turn values all to zeros
            rmag_err_table_1 = table_1['e_rmag']
    else:
        table_1 = FITS_table
        table_2 = cat_table
        RA_table_1 = table_1['obs_ra']
        Dec_table_1 = table_1['obs_dec']
        rmag_table_1 = table_1['obs_mag']
        flags_table_1 = table_1['flags']
        rmag_err_table_1 = 'nan'
        RA_table_2 = table_2['RAJ2000']
        Dec_table_2 = table_2['DEJ2000']
        table1_has_errs = False

        if "PPMXL" in cat_name:
            rmag_table_2 = table_2['r2mag']
            flags_table_2 = table_2['fl']
            rmag_err_table_2 = table_2['RAJ2000'] * 0  # PPMXL does not have r mag errors, so copy RA table column and turn values all to zeros
        elif "GAIA-DR2" in cat_name:
            rmag_table_2 = table_2['Gmag']
            rmag_err_table_2 = table_2['e_Gmag']
            flags_table_2 = table_2['Dup']
        elif "GAIA-DR3" in cat_name or "GAIA-DR4" in cat_name:
            rmag_table_2 = table_2['Gmag']
            rmag_err_table_2 = table_2['e_Gmag']
            flags_table_2 = table_2['Dup']
        else:
            rmag_table_2 = table_2['rmag']
            flags_table_2 = table_2['RAJ2000'] * 0  # UCAC4 does not have flags, so copy RA table column and turn values all to zeros
            rmag_err_table_2 = table_2['e_rmag']
    y = 0
    logger.debug("TIME: Table lengths: {} {}".format(len(Dec_table_1), len(Dec_table_2)))
    for value in Dec_table_1:
        if flags_table_1[y] < 1:
            # Convert masked elements to None to avoid warning error from Table.
            if not np.ma.is_masked(rmag_table_1[y]):
                rmag_table_1_temp = rmag_table_1[y]
            else:
                rmag_table_1_temp = None
            z = 0
            start = time.time()
            for source in Dec_table_2:
                if flags_table_2[z] < 1:
                    rmag_table_2_temp = rmag_table_2[z]
                    if abs(source - value) < dec_min_diff:
                        dec_min_diff = abs(source - value)
                        ra_table_1_temp = RA_table_1[y]
                        ra_table_2_temp = RA_table_2[z]
                        if abs(ra_table_1_temp - ra_table_2_temp) < ra_min_diff:
                            ra_min_diff = abs(ra_table_1_temp - ra_table_2_temp)
                            dec_cat_1 = value
                            dec_cat_2 = source
                            ra_cat_1 = ra_table_1_temp
                            ra_cat_2 = ra_table_2_temp
                            rmag_cat_1 = rmag_table_1_temp
                            rmag_cat_2 = rmag_table_2_temp
                            if rmag_cat_1 is not None and rmag_cat_2 is not None and not np.isnan(rmag_cat_1) and not np.isnan(rmag_cat_2):
                                rmag_diff = abs(rmag_cat_1 - rmag_cat_2)
                            else:
                                rmag_diff = None
                            rmag_error = None
                            # Calculate errors when possible, ignore when not.
                            try:
                                if table1_has_errs:
                                    rmag_error = float(rmag_err_table_1[y]) / 100.0
                                else:
                                    rmag_error = float(rmag_err_table_2[z]) / 100.0
                            except ValueError:
                                rmag_error = None
                z += 1
            end = time.time()
            if y <= 10:
                logger.debug("TIME: inner loop took {:.2f} seconds".format(end-start))
        if ra_min_diff < cross_match_diff_threshold and dec_min_diff < cross_match_diff_threshold:
            cross_match_list.append((ra_cat_1, ra_cat_2, ra_min_diff, dec_cat_1, dec_cat_2, dec_min_diff, rmag_cat_1, rmag_cat_2, rmag_error, rmag_diff))
        y += 1
        ra_min_diff = ra_min_diff_threshold
        dec_min_diff = dec_min_diff_threshold

    if len(cross_match_list) > 0:
        cross_match_table = Table(rows=cross_match_list, names=('RA Cat 1', 'RA Cat 2', 'RA diff', 'Dec Cat 1', 'Dec Cat 2',
                                                                'Dec diff', 'r mag Cat 1', 'r mag Cat 2', 'r mag err',
                                                                'r mag diff'), dtype=('f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))
    else:
        logger.warning("Did not find any cross matches")
        cross_match_table = None

    return cross_match_table


def get_zeropoint(cross_match_table, std_zeropoint_tolerance):
    """Computes a zeropoint from the two catalogues in 'cross_match_table' and iterates until all outliers are thrown out."""

    avg_zeropoint = 40.0
    std_zeropoint = 10.0
    num_iter = 0
    num_in_calc = 0
    r_mag_diff_threshold = 40.0
    count = 0

    while num_iter < 800:

        if std_zeropoint > std_zeropoint_tolerance:
            count = 0
            sum_r_mag_mean_numerator = 0.0
            sum_r_mag_mean_denominator = 0.0
            std_zeropoint_numerator = 0.0
            std_zeropoint_denominator = 0.0

            y = 0
            for value in cross_match_table['r mag diff']:
                if cross_match_table['r mag Cat 1'][y] != 'nan' and cross_match_table['r mag Cat 2'][y] != 'nan':
                    if abs(value - avg_zeropoint) < r_mag_diff_threshold:
                        if cross_match_table['r mag err'][y] < 0.01:
                            cross_match_table['r mag err'][y] += 0.001
                        sum_r_mag_mean_numerator += (value / cross_match_table['r mag err'][y])
                        sum_r_mag_mean_denominator += (1.0 / cross_match_table['r mag err'][y])
                        count += 1
                        num_in_calc = count
                y += 1

            if count > 2:
                avg_zeropoint = sum_r_mag_mean_numerator / sum_r_mag_mean_denominator  # weighted mean zeropoint
            else:
                avg_zeropoint = 40.0

            y = 0
            for value in cross_match_table['r mag diff']:
                if cross_match_table['r mag Cat 1'][y] != 'nan' and cross_match_table['r mag Cat 2'][y] != 'nan':
                    if abs(value - avg_zeropoint) < r_mag_diff_threshold:
                        std_zeropoint_numerator += ((1.0 / cross_match_table['r mag err'][y]) * (cross_match_table['r mag diff'][y] - avg_zeropoint)**2)
                        std_zeropoint_denominator += (1.0 / cross_match_table['r mag err'][y])
                y += 1

            if count > 2:
                std_zeropoint = sqrt(std_zeropoint_numerator / (((float(count) - 1)/float(count)) * std_zeropoint_denominator))
            else:
                std_zeropoint = 10.0

        r_mag_diff_threshold -= 0.05
        num_iter += 1

    return avg_zeropoint, std_zeropoint, count, num_in_calc


def propagate_gaia_positions(table, epoch_jyear, cat_epoch, missing_pm_error=MISSING_PM_ERROR_MAS_YR):
    """Propagate Gaia catalog positions from the catalog epoch <cat_epoch> to
    <epoch_jyear> (both Julian years) with their proper motions.
    <table> needs the Vizier columns RA_ICRS, DE_ICRS (degrees), e_RA_ICRS,
    e_DE_ICRS (mas), pmRA (= mu_alpha * cos(delta)), pmDE, e_pmRA, e_pmDE (mas/yr),
    Gmag and e_Gmag. The position errors are inflated by the proper motion
    error times the interval. Stars without a proper motion are left where
    they are with an error floor of <missing_pm_error> mas/yr times the interval.
    A new Table with the same number of rows and columns ra, dec, e_ra, e_dec
    (degrees), mag, e_mag is returned.
    (Linear propagation, no parallax or radial velocity term: good to < 1 mas
    for the intervals and proper motions of field stars)"""

    dt = epoch_jyear - cat_epoch

    def as_float_array(column):
        return np.ma.filled(np.ma.asarray(column, dtype=float), np.nan)

    def as_mas(column):
        values = as_float_array(column)
        unit = getattr(column, 'unit', None)
        if unit is not None and u.Unit(unit) != u.mas:
            values = (values * u.Unit(unit)).to(u.mas).value
        return values

    ra0 = as_float_array(table['RA_ICRS'])
    dec0 = as_float_array(table['DE_ICRS'])
    e_ra0 = as_mas(table['e_RA_ICRS'])
    e_dec0 = as_mas(table['e_DE_ICRS'])
    pm_ra = as_float_array(table['pmRA'])
    pm_dec = as_float_array(table['pmDE'])
    e_pm_ra = as_float_array(table['e_pmRA'])
    e_pm_dec = as_float_array(table['e_pmDE'])

    has_pm = np.isfinite(pm_ra) & np.isfinite(pm_dec)
    num_missing = int(np.sum(~has_pm))
    if num_missing > 0:
        logger.info("%d of %d stars have no proper motion; left at epoch %.1f with a %.0f mas/yr error floor",
                    num_missing, len(table), cat_epoch, missing_pm_error)
    pm_ra = np.where(has_pm, pm_ra, 0.0)
    pm_dec = np.where(has_pm, pm_dec, 0.0)
    e_pm_ra = np.where(has_pm & np.isfinite(e_pm_ra), e_pm_ra, missing_pm_error)
    e_pm_dec = np.where(has_pm & np.isfinite(e_pm_dec), e_pm_dec, missing_pm_error)

    cos_dec = np.clip(np.cos(np.radians(dec0)), 1e-9, None)
    ra = (ra0 + pm_ra * dt / MAS_PER_DEG / cos_dec) % 360.0
    dec = dec0 + pm_dec * dt / MAS_PER_DEG
    e_ra = np.sqrt(e_ra0**2 + (e_pm_ra * dt)**2) / MAS_PER_DEG
    e_dec = np.sqrt(e_dec0**2 + (e_pm_dec * dt)**2) / MAS_PER_DEG

    new_table = Table([ra, dec, e_ra, e_dec, as_float_array(table['Gmag']), as_float_array(table['e_Gmag'])],
                      names=('ra', 'dec', 'e_ra', 'e_dec', 'mag', 'e_mag'),
                      units=(u.deg, u.deg, u.deg, u.deg, u.mag, u.mag))

    return new_table


def reference_catalog_service(cat_name):
    """Return where the reference catalog <cat_name> is fetched from, as a tuple
    of the short name which follows the '@' in the WCCATTYP header keyword and a
    description: ('ESA', 'the ESA Gaia archive') for the catalogs in
    GAIA_ARCHIVE_TABLES and ('CDS', 'Vizier') for all others."""

    if cat_name in GAIA_ARCHIVE_TABLES:
        return 'ESA', 'the ESA Gaia archive'
    return 'CDS', 'Vizier'


def write_ldac(table, output_file, obsdate, source='Vizier'):
    """
    write out a reference catalog table in new FITS_LDAC file (mainly for use in SCAMP)
    input: <table>, an Astropy Table with columns ra, dec, e_ra, e_dec (all in degrees),
               mag, e_mag (e.g. from propagate_gaia_positions()),
           <output_file>, filename to write out,
           <obsdate>, the epoch (Julian years) of the positions, written to the OBSDATE column
           [source], the service the table was obtained through, recorded in the file's header
    return: number of sources written to file
    """

    # create primary header (empty)
    primaryhdu = fits.PrimaryHDU(header=fits.Header())

    # create header table
    hdr_col = fits.Column(name='Field Header Card', format='1680A',
                          array=["obtained through {}, positions at epoch {:.4f}".format(source, obsdate)])
    hdrhdu = fits.BinTableHDU.from_columns(fits.ColDefs([hdr_col]))
    hdrhdu.header['EXTNAME'] = 'LDAC_IMHEAD'
    # hdrhdu.header['TDIM1'] = ('(80, 36)') # remove?

    # create data table
    colname_dict = { 'ra'    : 'XWIN_WORLD',
                     'dec'   : 'YWIN_WORLD',
                     'e_ra'  : 'ERRAWIN_WORLD',
                     'e_dec' : 'ERRBWIN_WORLD',
                     'mag'   : 'MAG',
                     'e_mag' : 'MAGERR'
                   }
    format_dict = { 'ra'    : '1D',
                    'dec'   : '1D',
                    'e_ra'  : '1E',
                    'e_dec' : '1E',
                    'mag'   : '1E',
                    'e_mag' : '1E'
                  }
    disp_dict = { 'ra'    : 'F13.8',
                  'dec'   : 'F13.8',
                  'e_ra'  : 'F13.8',
                  'e_dec' : 'F13.8',
                  'mag'   : 'F8.4',
                  'e_mag' : 'F8.5'
                }
    unit_dict = { 'ra'    : 'deg',
                  'dec'   : 'deg',
                  'e_ra'  : 'deg',
                  'e_dec' : 'deg',
                  'mag'   : 'mag',
                  'e_mag' : 'mag'
                }

    data_cols = []
    for col_name in table.columns:
        if col_name not in list(colname_dict.keys()):
            continue
        data_cols.append(fits.Column(name=colname_dict[col_name],
                                     format=format_dict[col_name],
                                     array=table[col_name],
                                     unit=unit_dict[col_name],
                                     disp=disp_dict[col_name]))

    data_cols.append(fits.Column(name='OBSDATE',
                                 disp='F13.8',
                                 format='1D',
                                 unit='yr',
                                 array=np.full(len(table), float(obsdate))))

    datahdu = fits.BinTableHDU.from_columns(fits.ColDefs(data_cols))
    datahdu.header['EXTNAME'] = 'LDAC_OBJECTS'

    num_sources = len(table)

    # # combine HDUs and write file
    hdulist = fits.HDUList([primaryhdu, hdrhdu, datahdu])
    if float(astropyversion.split('.')[0]) > 1:
        hdulist.writeto(output_file, overwrite=True)
    elif float(astropyversion.split('.')[1]) >= 3:
        hdulist.writeto(output_file, overwrite=True)
    else:
        hdulist.writeto(output_file, clobber=True)

    logger.info('wrote {:d} sources from {} to LDAC file'.format(num_sources, output_file))

    return num_sources


def parse_catfile_name(cat_file, cat_type='*.cat'):
    """Parse the name of a reference catalog file as written by get_reference_catalog(),
    e.g. 'GAIA-DR3_228.33+38.40_6.7500mx4.5000m_2026.5271.cat' (the epoch suffix is
    absent on files written before the positions were propagated to the epoch of
    observation). A dict with keys cat_name, ra, dec (degrees), width, height
    (strings e.g. '6.7500m') and epoch (Julian years or None) is returned, or
    None if the name does not match."""

    extension = re.escape(cat_type.replace('*', ''))
    regex = re.compile(r"([a-zA-Z0-9-]+)_(\d{0,3}\.\d*)([+-]\d*\.\d*)_(\d*\.\d*m)x(\d*\.\d*m)(?:_(\d{4}\.\d+))?" + extension + "$")

    m = regex.search(os.path.basename(cat_file))
    if m is None:
        return None
    epoch = float(m.group(6)) if m.group(6) is not None else None
    name_parts = { 'cat_name' : m.group(1),
                   'ra' : float(m.group(2)),
                   'dec' : float(m.group(3)),
                   'width' : m.group(4),
                   'height' : m.group(5),
                   'epoch' : epoch
                 }
    return name_parts


def refcat_epoch_from_name(cat_file, cat_type='*.cat'):
    """Return the epoch (Julian years) encoded in the name of reference catalog
    <cat_file> (see parse_catfile_name()) or None if there isn't one"""

    name_parts = parse_catfile_name(cat_file, cat_type)
    if name_parts is None:
        return None
    return name_parts['epoch']


def convert_catfile_to_corners(cat_file, cat_type='*.cat'):
    top_left = None
    bottom_right = None

    name_parts = parse_catfile_name(cat_file, cat_type)
    if name_parts is not None:
        width = float(name_parts['width'][:-1]) / 60.0 / 2.0
        height = float(name_parts['height'][:-1]) / 60.0 / 2.0
        top_left = (name_parts['ra']+width, name_parts['dec']+height)
        bottom_right = (name_parts['ra']-width, name_parts['dec']-height)
    return top_left, bottom_right


def existing_catalog_coverage(dest_dir, ra, dec, width, height, cat_name="GAIA-DR3", cat_type='*.cat', dbg=False, epoch=None, epoch_tolerance=REFCAT_EPOCH_TOLERANCE):
    """Search in <dest_dir> for catalogs of type [cat_name] that cover the
    pointing specified by <ra, dec> and with area <width, height>. If [epoch]
    (Julian years) is given, the catalog's name must also carry an epoch within
    [epoch_tolerance] years of it; if it is None, only catalogs without an epoch
    in their name are considered. The last match that covers the area is
    returned otherwise None is returned"""

    cat_file = None
    cat_path = os.path.join(dest_dir, '')
    if os.path.isdir(cat_path):
        cat_files = glob(cat_path + cat_name + cat_type)
        if len(cat_files) >= 1:
            unit = width[-1]
            if unit == 'm':
                half_width = float(width[0:-1]) / 60.0 / 2.0
            elif unit == 'd':
                half_width = float(width[0:-1]) / 2.0
            else:
                logger.error("Unrecognized unit")
                half_width = float(width) / 2.0
            unit = height[-1]
            if unit == 'm':
                half_height = float(height[0:-1]) / 60.0 / 2.0
            elif unit == 'd':
                half_height = float(height[0:-1]) / 2.0
            else:
                logger.error("Unrecognized unit")
                half_height = float(height) / 2.0
            top_left = (ra + half_width, dec + half_height)
            bottom_right = (ra - half_width, dec - half_height)
            if dbg:
                print("Frame=", top_left, bottom_right)
            for test_file in cat_files:
                if dbg:
                    print("catalog=", test_file)
                cat_top_left, cat_bottom_right = convert_catfile_to_corners(test_file, cat_type)
                if dbg:
                    print("Catalog=", cat_top_left, cat_bottom_right)
                if cat_top_left is not None and cat_bottom_right is not None:
                    if cat_top_left[0] >= top_left[0] and cat_bottom_right[0] <= bottom_right[0] and\
                            cat_top_left[1] >= top_left[1] and cat_bottom_right[1] <= bottom_right[1]:
                        cat_epoch = refcat_epoch_from_name(test_file, cat_type)
                        if epoch is None:
                            epoch_ok = cat_epoch is None
                        else:
                            epoch_ok = cat_epoch is not None and abs(cat_epoch - epoch) <= epoch_tolerance
                        if epoch_ok:
                            cat_file = test_file
                            if dbg:
                                print(" Inside bounds")
                        elif dbg:
                            print(" Inside bounds but epoch", cat_epoch, "does not match", epoch)
                    else:
                        if dbg:
                            print("Outside bounds")
    return cat_file


def get_reference_catalog(dest_dir, ra, dec, set_width, set_height, cat_name="GAIA-DR3", set_row_limit=10000, rmag_limit="<=18.0", dbg=False, epoch=None):
    """Download and save a Gaia catalog [cat_name] (defaults to 'GAIA-DR3') into
    the passed <dest_dir> around the passed (ra, dec) co-ordinates and width and
    height (which are increased by 50%). The star positions are propagated with
    their proper motions from the catalog epoch to <epoch> (the mid-time of the
    observation as a UTC datetime, or a Julian epoch in TT as a float), which is
    required. The catalog file will be of the form
    <dest_dir>/<cat_name>_<ra><dec>_<width>x<height>_<epoch>.cat
    e.g. GAIA-DR3_228.33+38.40_6.7500mx4.5000m_2026.5271.cat
    The path to the reference catalog and the number of sources written are
    returned. If a catalog that covers the area and is within
    REFCAT_EPOCH_TOLERANCE years of <epoch> already exists, its path and '-1'
    will be returned.
    """

    num_sources = None

    if cat_name not in GAIA_CATALOG_EPOCHS:
        raise ValueError("Unsupported reference catalog {} (not one of {})".format(cat_name, ', '.join(GAIA_CATALOG_EPOCHS)))
    if epoch is None:
        raise ValueError("An epoch is needed to propagate the {} positions to the epoch of observation".format(cat_name))
    epoch_jyear = datetime_to_jyear_tt(epoch) if isinstance(epoch, datetime) else float(epoch)

    # Check for existing reference catalog
    refcat = existing_catalog_coverage(dest_dir, ra, dec, set_width, set_height, cat_name, '*.cat', dbg, epoch=epoch_jyear)
    if dbg:
        print("refcat=", refcat)
    if refcat is not None and os.path.exists(refcat):
        logger.debug("Reference catalog {} already exists".format(refcat))
        return refcat, -1

    # Add 50% to passed width and height in lieu of actual calculation of extent
    # of a series of frames
    units = set_width[-1]
    try:
        ref_width = float(set_width[:-1]) * 1.5
        ref_width = "{:.4f}{}".format(ref_width, units)
    except ValueError:
        ref_width = set_width
    units = set_height[-1]
    try:
        ref_height = float(set_height[:-1]) * 1.5
        ref_height = "{:.4f}{}".format(ref_height, units)
    except ValueError:
        ref_height = set_height
    if cat_name in GAIA_ARCHIVE_TABLES:
        cat_table, final_cat_name = get_gaia_archive_catalog_table(ra, dec, ref_width, ref_height, cat_name, set_row_limit, rmag_limit)
    else:
        cat_table, final_cat_name = get_vizier_catalog_table(ra, dec, ref_width, ref_height, cat_name, set_row_limit, rmag_limit)

    # Rewrite name of catalog to include position, size and epoch
    refcat = "{}_{ra:.2f}{dec:+.2f}_{width}x{height}_{epoch:.4f}.cat".format(cat_name, ra=ra, dec=dec, width=ref_width, height=ref_height, epoch=epoch_jyear)
    refcat = os.path.join(dest_dir, refcat)

    if final_cat_name != cat_name:
        logger.warning("Did not get catalog type that was expected ({} vs {})".format(final_cat_name, cat_name))
        refcat = None
    elif len(cat_table) == 0:
        logger.warning("No {} stars found for {}".format(cat_name, os.path.basename(refcat)))
        refcat = None
    else:
        ref_table = propagate_gaia_positions(cat_table, epoch_jyear, GAIA_CATALOG_EPOCHS[cat_name])
        num_sources = write_ldac(ref_table, refcat, epoch_jyear, source=reference_catalog_service(cat_name)[1])
    return refcat, num_sources


class FITSHdrException(Exception):
    """Raised when a required FITS header keyword is missing"""

    def __init__(self, keyword):
        self.keyword = keyword

    def __str__(self):
        return "Required keyword '" + self.keyword + "' missing"


class FITSTblException(Exception):
    """Raised when a required FITS table column is missing"""

    def __init__(self, column):
        self.column = column

    def __str__(self):
        return "Required column '" + self.column + "' missing"


def oracdr_catalog_mapping():
    """Returns two dictionaries of the mapping between the FITS header and table
    items and CatalogItem quantities for LCOGT ORAC-DR pipeline format catalog
    files."""

    header_dict = { 'site_id'    : 'SITEID',
                    'enc_id'     : 'ENCID',
                    'tel_id'     : 'TELID',
                    'instrument' : 'INSTRUME',
                    'filter'     : 'FILTER',
                    'framename'  : 'ORIGNAME',
                    'exptime'    : 'EXPTIME',
                    'obs_date'   : 'DATE-OBS',
                    'field_center_ra' : 'RA',
                    'field_center_dec' : 'DEC',
                    'field_width' : 'SEXIMASX',
                    'field_height' : 'SEXIMASY',
                    'pixel_scale' : 'SECPIX',
                    'zeropoint'  : 'L1ZP',
                    'zeropoint_err' : 'L1ZPERR',
                    'zeropoint_src' : 'L1ZPSRC',
                    'fwhm'          : 'L1FWHM',
                    'astrometric_fit_rms'    : 'WCSRDRES',
                    'astrometric_fit_status' : 'WCSERR',
                    'astrometric_fit_nstars' : 'WCSMATCH',
                    'astrometric_catalog'    : 'WCCATTYP',
                    'astrometric_epoch'      : '<WCSREPOC>',
                    'gain'          : 'GAIN',
                    'saturation'    : 'SATURATE'
                  }

    table_dict = OrderedDict([
                    ('ccd_x'         , 'X_IMAGE'),
                    ('ccd_y'         , 'Y_IMAGE'),
                    ('obs_ra'        , 'ALPHA_J2000'),
                    ('obs_dec'       , 'DELTA_J2000'),
                    ('obs_ra_err'    , 'ERRX2_WORLD'),
                    ('obs_dec_err'   , 'ERRY2_WORLD'),
                    ('major_axis'    , 'A_IMAGE'),
                    ('minor_axis'    , 'B_IMAGE'),
                    ('ccd_pa'        , 'THETA_IMAGE'),
                    ('obs_mag'       , 'FLUX_AUTO'),
                    ('obs_mag_err'   , 'FLUXERR_AUTO'),
                    ('obs_sky_bkgd'  , 'BACKGROUND'),
                    ('flags'         , 'FLAGS'),
                    ('flux_max'      , 'FLUX_MAX'),
                    ('threshold'     , 'THRESHOLD'),
                 ])

    return header_dict, table_dict


def fitsldac_catalog_mapping():
    """Returns two dictionaries of the mapping between the FITS header and table
    items and CatalogItem quantities for FITS_LDAC format catalog files (as used
    by SCAMP)."""

    header_dict = { 'site_id'    : 'SITEID',
                    'enc_id'     : 'ENCID',
                    'tel_id'     : 'TELID',
                    'instrument' : 'INSTRUME',
                    'filter'     : 'FILTER',
                    'framename'  : 'ORIGNAME',
                    'exptime'    : 'EXPTIME',
                    'obs_date'   : 'DATE-OBS',
                    'field_center_ra' : 'RA',
                    'field_center_dec' : 'DEC',
                    'field_width' : 'NAXIS1',
                    'field_height' : 'NAXIS2',
#                    'pixel_scale' : 'SECPIX',
                    'pixel_scale' : '<WCS>',
                    'zeropoint'  : 'L1ZP',
                    'zeropoint_err' : 'L1ZPERR',
                    'zeropoint_src' : '<L1ZPSRC>',
                    'fwhm'          : 'L1FWHM',
                    'astrometric_fit_rms'    : '<WCSRDRES>',
                    'astrometric_fit_status' : 'WCSERR',
                    'astrometric_fit_nstars' : '<WCSMATCH>',
                    'astrometric_catalog'    : '<WCCATTYP>',
                    'astrometric_epoch'      : '<WCSREPOC>',
                    'reduction_level'        : '<RLEVEL>',
                    'aperture_radius_pixels' : 'SEXAPED1',
                    'aperture_radius_arcsec' : '<SEXAPED1>'
                  }

    table_dict = OrderedDict([
                    ('ccd_x'         , 'XWIN_IMAGE'),
                    ('ccd_y'         , 'YWIN_IMAGE'),
                    ('obs_ra'        , 'ALPHA_J2000'),
                    ('obs_dec'       , 'DELTA_J2000'),
                    ('obs_ra_err'    , 'ERRX2_WORLD'),
                    ('obs_dec_err'   , 'ERRY2_WORLD'),
                    ('major_axis'    , 'AWIN_IMAGE'),
                    ('minor_axis'    , 'BWIN_IMAGE'),
                    ('ccd_pa'        , 'THETAWIN_IMAGE'),
                    ('obs_mag'       , 'FLUX_APER'),
                    ('obs_mag_err'   , 'FLUXERR_APER'),
                    ('obs_sky_bkgd'  , 'BACKGROUND'),
                    ('flags'         , 'FLAGS'),
                    ('flux_max'      , 'FLUX_MAX'),
                    ('threshold'     , 'MU_THRESHOLD'),
                 ])

    return header_dict, table_dict


def banzai_catalog_mapping():
    """Returns two dictionaries of the mapping between the FITS header and table
    items and CatalogItem quantities for new pipeline (BANZAI) format catalog
    files. Items in angle brackets (<FOO>) need to be derived (pixel scale)
    or assumed as they are missing from the headers."""

    header_dict = { 'site_id'    : 'SITEID',
                    'enc_id'     : 'ENCID',
                    'tel_id'     : 'TELID',
#                    'telclass'   : 'TELID#0_3',
                    'instrument' : 'INSTRUME',
                    'filter'     : 'FILTER',
                    'framename'  : 'ORIGNAME',
                    'exptime'    : 'EXPTIME',
                    'obs_date'   : 'DATE-OBS',
                    'block_start': 'BLKSDATE',
                    'block_end'  : 'BLKEDATE',
                    'groupid'    : 'GROUPID',
                    'request_number' : 'REQNUM',
                    'tracking_number' : 'TRACKNUM',
                    'object_name' : 'OBJECT',
                    'num_exposures' : 'FRMTOTAL',
                    'proposal' : 'PROPID',
                    'trackrate_frac' : '<TRACFRAC>',
                    'field_center_ra' : 'RA',
                    'field_center_dec' : 'DEC',
                    'field_width' : 'NAXIS1',
                    'field_height' : 'NAXIS2',
                    'pixel_scale' : '<WCS>',
                    'zeropoint'     : '<L1ZP>',
                    'zeropoint_err' : '<L1ZPERR>',
                    'zeropoint_src' : '<L1ZPSRC>',
                    'zeropoint_aperture_pixels' : '<L1ZPAPER>',
                    'color_used'    : '<L1COLORU>',
                    'color'         : '<L1COLOR>',
                    'color_err'     : '<L1COLERR>',
                    'fwhm'          : '<L1FWHM>',
                    'astrometric_fit_rms'    : '<WCSRDRES>',
                    'astrometric_fit_status' : 'WCSERR',
                    'astrometric_fit_nstars' : '<WCSMATCH>',
                    'astrometric_catalog'    : '<WCCATTYP>',
                    'astrometric_epoch'      : '<WCSREPOC>',
                    'photometric_catalog'    : '<L1PHTCAT>',
                    'reduction_level'        : 'RLEVEL',
                    'gain'          : 'GAIN',
                    'saturation'    : '<MAXLIN>'
                  }

    table_dict = OrderedDict([
                    ('ccd_x'         , 'XWIN'),
                    ('ccd_y'         , 'YWIN'),
                    ('obs_ra'        , 'RA'),
                    ('obs_dec'       , 'DEC'),
                    # ('obs_ra_err'    , 'ERRX2_WORLD'),
                    # ('obs_dec_err'   , 'ERRY2_WORLD'),
                    ('major_axis'    , 'A'),
                    ('minor_axis'    , 'B'),
                    ('ccd_pa'        , 'THETA'),
                    ('obs_mag'       , 'FLUX'),
                    ('obs_mag_err'   , 'FLUXERR'),
                    ('obs_sky_bkgd'  , 'BACKGROUND'),
                    ('flags'         , 'FLAG'),
                    # ('flux_max'      , 'FLUX_MAX'),
                    # ('threshold'     , 'MU_THRESHOLD'),
                 ])

    return header_dict, table_dict


def banzai_ldac_catalog_mapping():
    """Returns two dictionaries of the mapping between the FITS header and table
    items and CatalogItem quantities for FITS_LDAC catalogs extracted from the
    new pipeline (BANZAI) format files. Items in angle brackets (<FOO>) need to
    be derived (pixel scale) or assumed as they are missing from the headers."""

    header_dict = { 'site_id'    : 'SITEID',
                    'enc_id'     : 'ENCID',
                    'tel_id'     : 'TELID',
                    'instrument' : 'INSTRUME',
                    'filter'     : 'FILTER',
                    'framename'  : 'ORIGNAME',
                    'exptime'    : 'EXPTIME',
                    'obs_date'   : 'DATE-OBS',
                    'field_center_ra' : 'RA',
                    'field_center_dec' : 'DEC',
                    'field_width' : 'NAXIS1',
                    'field_height' : 'NAXIS2',
                    'pixel_scale' : '<WCS>',
                    'zeropoint'     : '<L1ZP>',
                    'zeropoint_err' : '<L1ZPERR>',
                    'zeropoint_src' : '<L1ZPSRC>',
                    'zeropoint_aperture_pixels' : '<L1ZPAPER>',
                    'fwhm'          : '<L1FWHM>',
                    'astrometric_fit_rms'    : '<WCSRDRES>',
                    'astrometric_fit_status' : 'WCSERR',
                    'astrometric_fit_nstars' : '<WCSMATCH>',
                    'astrometric_catalog'    : '<WCCATTYP>',
                    'astrometric_epoch'      : '<WCSREPOC>',
                    'photometric_catalog'    : '<L1PHTCAT>',
                    'reduction_level'        : 'RLEVEL',
                    'aperture_radius_pixels' : 'SEXAPED1',
                    'aperture_radius_arcsec' : '<SEXAPED1>'
                  }

    table_dict = OrderedDict([
                    ('ccd_x'         , 'XWIN_IMAGE'),
                    ('ccd_y'         , 'YWIN_IMAGE'),
                    ('obs_ra'        , 'ALPHA_J2000'),
                    ('obs_dec'       , 'DELTA_J2000'),
                    ('obs_ra_err'    , 'ERRX2_WORLD'),
                    ('obs_dec_err'   , 'ERRY2_WORLD'),
                    ('major_axis'    , 'AWIN_IMAGE'),
                    ('minor_axis'    , 'BWIN_IMAGE'),
                    ('ccd_pa'        , 'THETAWIN_IMAGE'),
                    ('obs_mag'       , 'FLUX_APER'),
                    ('obs_mag_err'   , 'FLUXERR_APER'),
                    ('obs_sky_bkgd'  , 'BACKGROUND'),
                    ('flags'         , 'FLAGS'),
                    ('flux_max'      , 'FLUX_MAX'),
                    ('threshold'     , 'MU_THRESHOLD'),
                 ])

    return header_dict, table_dict


def photpipe_ldac_catalog_mapping():
    """Returns two dictionaries of the mapping between the FITS header and table
    items and CatalogItem quantities for FITS_LDAC catalogs produced from LCO
    data by the photometrypipeline. Items in angle brackets (<FOO>) need to
    be derived (pixel scale) or assumed as they are missing from the headers.
    Also returns a list of keywords which need to converted from str to float"""

    header_dict = { 'site_id'    : 'SITEID',
                    'enc_id'     : 'ENCID',
                    'tel_id'     : 'TELID',
                    'instrument' : 'INSTRUME',
                    'filter'     : 'FILTER',
                    'framename'  : 'ORIGNAME',
                    'exptime'    : 'EXPTIME',
                    'obs_date'   : 'DATE-OBS',
                    'field_center_ra' : 'RA',
                    'field_center_dec' : 'DEC',
                    'field_width' : 'NAXIS1',
                    'field_height' : 'NAXIS2',
                    'pixel_scale' : '<WCS>',
                    'zeropoint'     : '<L1ZP>',
                    'zeropoint_err' : '<L1ZPERR>',
                    'zeropoint_src' : '<L1ZPSRC>',
                    'fwhm'          : '<L1FWHM>',
                    'astrometric_fit_rms'    : '<ASTRRMSx>',
                    'astrometric_fit_status' : '<ASTIRMSx>',
                    'astrometric_fit_nstars' : '<WCSMATCH>',
                    'astrometric_catalog'    : 'REGCAT',
                    'astrometric_epoch'      : '<WCSREPOC>',
                    'reduction_level'        : 'RLEVEL',
                    'aperture_radius_pixels' : 'SEXAPED1',
                    'aperture_radius_arcsec' : '<SEXAPED1>'
                  }

    table_dict = OrderedDict([
                    ('ccd_x'         , 'XWIN_IMAGE'),
                    ('ccd_y'         , 'YWIN_IMAGE'),
                    ('obs_ra'        , 'XWIN_WORLD'),
                    ('obs_dec'       , 'YWIN_WORLD'),
#                    ('obs_ra_err'    , 'ERRX2_WORLD'),
#                    ('obs_dec_err'   , 'ERRY2_WORLD'),
                    ('major_axis'    , 'A_IMAGE'),
                    ('minor_axis'    , 'B_IMAGE'),
                    ('ccd_pa'        , 'THETA_IMAGE'),
                    ('obs_mag'       , 'FLUX_APER'),
                    ('obs_mag_err'   , 'FLUXERR_APER'),
#                    ('obs_sky_bkgd'  , 'BACKGROUND'),
                    ('flags'         , 'FLAGS'),
                    ('flux_max'      , 'FLUX_MAX'),
#                    ('threshold'     , 'MU_THRESHOLD'),
                    ('fwhm'          , 'FWHM_IMAGE'),
                 ])

    broken_keywords = ['EQUINOX', 'CRVAL1', 'CRVAL2', 'CRPIX1', 'CRPIX2',\
        'CD1_1', 'CD1_2', 'CD2_1', 'CD2_2', 'PV1_x', 'PV2_x',\
        'ASTIRMSx', 'ASTRRMSx', 'FLXSCALE', 'MAGZEROP', 'PHOTIRMS' ]

    return header_dict, table_dict, broken_keywords


def swope_ldac_catalog_mapping(fixed_values_map={}):
    """Returns thre dictionaries of the mapping between the FITS header and table
    items and CatalogItem quantities for FITS_LDAC catalogs extracted from the
    Swope format files, along with the updated fixed_values_map).
    Items in angle brackets (<FOO>) need to be derived (pixel scale) or
    assumed (from the fixed_values_map) as they are missing from the headers."""

    new_fixed_map = { '<PROPID>'    : 'SWOPE2022', # Default proposal for Swope data (which has no proposal info in the header)
                      '<SITECODE>'  : '304',
                      '<L1ZPSRC>'   : 'N/A',
                      '<WCSERR>'    : -99,
                      '<RLEVEL>'    : 71
                    }
    fixed_values_map.update(new_fixed_map)

    header_dict = { 'site_code'  : '<SITECODE>',
                    'site_id'    : 'SITENAME',
                    'tel_id'     : 'TELESCOP',
                    'instrument' : 'INSTRUME',
                    'filter'     : 'FILTER',
                    'framename'  : 'FILENAME',
                    'exptime'    : 'EXPTIME',
                    'obs_date'   : 'DATE-OBS',
                    'block_start': '<NIGHT>',
                    'block_end'  : '<NIGHT>',
                    'groupid'    : '<NIGHT>',
                    'request_number' : '<NIGHT>',
                    'tracking_number' : '<NIGHT>',
                    'object_name' : 'OBJECT',
                    'num_exposures' : 'NLOOPS',
                    'proposal' : '<PROPID>',
                    'trackrate_frac' : '<TRACFRAC>',
                    'field_center_ra' : 'RA',
                    'field_center_dec' : 'DEC',
                    'field_width' : 'NAXIS1',
                    'field_height' : 'NAXIS2',
                    'pixel_scale' : '<WCS>',
                    'zeropoint'     : '<L1ZP>',
                    'zeropoint_err' : '<L1ZPERR>',
                    'zeropoint_src' : '<L1ZPSRC>',
                    'zeropoint_aperture_pixels' : '<L1ZPAPER>',
                    'fwhm'          : '<L1FWHM>',
                    'astrometric_fit_rms'    : '<WCSRDRES>',
                    'astrometric_fit_status' : '<WCSERR>',
                    'astrometric_fit_nstars' : '<WCSMATCH>',
                    'astrometric_catalog'    : '<WCCATTYP>',
                    'astrometric_epoch'      : '<WCSREPOC>',
                    'photometric_catalog'    : '<L1PHTCAT>',
                    'reduction_level'        : '<RLEVEL>',
                    'aperture_radius_pixels' : '<SEXAPED1>',
                    'aperture_radius_arcsec' : '<SEXAPED1>'
                  }

    table_dict = OrderedDict([
                    ('ccd_x'         , 'XWIN_IMAGE'),
                    ('ccd_y'         , 'YWIN_IMAGE'),
                    ('obs_ra'        , 'ALPHA_J2000'),
                    ('obs_dec'       , 'DELTA_J2000'),
                    ('obs_ra_err'    , 'ERRX2_WORLD'),
                    ('obs_dec_err'   , 'ERRY2_WORLD'),
                    ('major_axis'    , 'AWIN_IMAGE'),
                    ('minor_axis'    , 'BWIN_IMAGE'),
                    ('ccd_pa'        , 'THETAWIN_IMAGE'),
                    ('obs_mag'       , 'FLUX_APER'),
                    ('obs_mag_err'   , 'FLUXERR_APER'),
                    ('obs_sky_bkgd'  , 'BACKGROUND'),
                    ('flags'         , 'FLAGS'),
                    ('flux_max'      , 'FLUX_MAX'),
                    ('threshold'     , 'MU_THRESHOLD'),
                 ])

    return header_dict, table_dict, fixed_values_map


def mro_ldac_catalog_mapping(fixed_values_map={}):
    """Returns thre dictionaries of the mapping between the FITS header and table
    items and CatalogItem quantities for FITS_LDAC catalogs extracted from the
    MRO format files, along with the updated fixed_values_map.
    Items in angle brackets (<FOO>) need to be derived (pixel scale) or
    assumed (from the fixed_values_map) as they are missing from the headers."""

    new_fixed_map = { '<PROPID>'    : 'MRO2022', # Default proposal in case info is missing in the header)
                      '<SITECODE>'  : 'H01',
                      '<SITENAME>'  : 'MRO',
                      '<TELESCOPE>' : '2m4 MRO 2.4-meter',
                      '<L1ZPSRC>'   : 'N/A',
                      '<WCCATTYP>'  : '',
                      '<WCSERR>'    : -99,
                      '<WCSRDRES>'  : -99,
                      'PIXSCALE' : 0.1323658386327315, # From f/length in optics table on http://www.mro.nmt.edu/data/2.4m/
                      '<RLEVEL>'    : 61
                    }
    fixed_values_map.update(new_fixed_map)

    header_dict = { 'site_code'  : '<SITECODE>',
                    'site_id'    : '<SITENAME>',
                    'tel_id'     : '<TELESCOPE>',
                    'instrument' : 'INSTRUME',
                    'filter'     : '<FILTER>',
                    'framename'  : 'FILENAME',
                    'exptime'    : 'EXPTIME',
                    'obs_date'   : 'DATE-OBS',
                    'block_start': '<FILENAME>',
                    'block_end'  : '<FILENAME>',
                    'groupid'    : '<FILENAME>',
                    'request_number' : '<FILENAME>',
                    'tracking_number' : '<FILENAME>',
                    'object_name' : 'OBJECT',
#                    'num_exposures' : 'NLOOPS',
                    'proposal' : 'PROJID',
                    'trackrate_frac' : '<TRACFRAC>',
                    'field_center_ra' : 'RA',
                    'field_center_dec' : 'DEC',
                    'field_width' : 'NAXIS1',
                    'field_height' : 'NAXIS2',
                    'pixel_scale' : '<WCS>',
                    'xbinning' : 'XBINNING',
                    'ybinning' : 'YBINNING',
                    'zeropoint'     : '<L1ZP>',
                    'zeropoint_err' : '<L1ZPERR>',
                    'zeropoint_src' : '<L1ZPSRC>',
                    'zeropoint_aperture_pixels' : '<L1ZPAPER>',
                    'fwhm'          : '<L1FWHM>',
                    'astrometric_fit_rms'    : '<WCSRDRES>',
                    'astrometric_fit_status' : '<WCSERR>',
                    'astrometric_fit_nstars' : '<WCSMATCH>',
                    'astrometric_catalog'    : '<WCCATTYP>',
                    'astrometric_epoch'      : '<WCSREPOC>',
                    'photometric_catalog'    : '<L1PHTCAT>',
                    'reduction_level'        : '<RLEVEL>',
                    'aperture_radius_pixels' : '<SEXAPED1>',
                    'aperture_radius_arcsec' : '<SEXAPED1>'
                  }

    table_dict = OrderedDict([
                    ('ccd_x'         , 'XWIN_IMAGE'),
                    ('ccd_y'         , 'YWIN_IMAGE'),
                    ('obs_ra'        , 'ALPHA_J2000'),
                    ('obs_dec'       , 'DELTA_J2000'),
                    ('obs_ra_err'    , 'ERRX2_WORLD'),
                    ('obs_dec_err'   , 'ERRY2_WORLD'),
                    ('major_axis'    , 'AWIN_IMAGE'),
                    ('minor_axis'    , 'BWIN_IMAGE'),
                    ('ccd_pa'        , 'THETAWIN_IMAGE'),
                    ('obs_mag'       , 'FLUX_APER'),
                    ('obs_mag_err'   , 'FLUXERR_APER'),
                    ('obs_sky_bkgd'  , 'BACKGROUND'),
                    ('flags'         , 'FLAGS'),
                    ('flux_max'      , 'FLUX_MAX'),
                    ('threshold'     , 'MU_THRESHOLD'),
                 ])

    return header_dict, table_dict, fixed_values_map


def hotpants_catalog_mapping():
    """Returns two dictionaries of the mapping between the FITS header and table
    items and CatalogItem quantities for HOTPANTS format image & convolution kernel
    files. Items in angle brackets (<FOO>) need to be derived (pixel scale)
    or assumed as they are missing from the headers."""

    header_dict = { 'site_id'    : 'SITEID',
                    'enc_id'     : 'ENCID',
                    'tel_id'     : 'TELID',
#                    'telclass'   : 'TELID#0_3',
                    'instrument' : 'INSTRUME',
                    'filter'     : 'FILTER',
                    'framename'  : 'ORIGNAME',
                    'exptime'    : 'EXPTIME',
                    'obs_date'   : 'DATE-OBS',
                    'block_start': 'BLKSDATE',
                    'block_end'  : 'BLKEDATE',
                    'groupid'    : 'GROUPID',
                    'request_number' : 'REQNUM',
                    'tracking_number' : 'TRACKNUM',
                    'object_name' : 'OBJECT',
                    'num_exposures' : 'FRMTOTAL',
                    'proposal' : 'PROPID',
                    'trackrate_frac' : '<TRACFRAC>',
                    'field_center_ra' : 'RA',
                    'field_center_dec' : 'DEC',
                    'field_width' : 'NAXIS1',
                    'field_height' : 'NAXIS2',
                    'pixel_scale' : '<WCS>',
                    'zeropoint'     : '<L1ZP>',
                    'zeropoint_err' : '<L1ZPERR>',
                    'zeropoint_src' : '<L1ZPSRC>',
                    'zeropoint_aperture_pixels' : '<L1ZPAPER>',
                    'color_used'    : '<L1COLORU>',
                    'color'         : '<L1COLOR>',
                    'color_err'     : '<L1COLERR>',
                    'fwhm'          : '<L1FWHM>',
                    'astrometric_fit_rms'    : '<WCSRDRES>',
                    'astrometric_fit_status' : 'WCSERR',
                    'astrometric_fit_nstars' : '<WCSMATCH>',
                    'astrometric_catalog'    : '<WCCATTYP>',
                    'astrometric_epoch'      : '<WCSREPOC>',
                    'photometric_catalog'    : '<L1PHTCAT>',
                    'reduction_level'        : 'RLEVEL',
                    'gain'          : 'GAIN',
                    'saturation'    : '<MAXLIN>'
                  }

    table_dict = OrderedDict([
                    ('region0', 'Region0'),
                    ('region1', 'Region1'),
                    ('region2', 'Region2'),
                    ('region3', 'Region3'),
                    ('region4', 'Region4'),
                    ('region5', 'Region5'),
                    ('region6', 'Region6'),
                    ('region7', 'Region7'),
                    ('region8', 'Region8')
                 ])

    return header_dict, table_dict


def convert_to_string_value(value):
    left_end = value.find("'")
    right_end = value.rfind("'")
    value = value[left_end+1:right_end]
    string = value.strip()
    return string


def fits_ldac_to_header(header_array):
    header = fits.Header()
    i = 0
    # Ignore END
    while i < len(header_array)-1:
        card = header_array[i]
        keyword = card[0:8]
        if len(card.strip()) != 0:
            if keyword.rstrip() == "COMMENT":
                comment_text = card[8:]
                header.add_comment(comment_text)
            elif keyword.rstrip() != "HISTORY":
                comment_loc = card.rfind(' /')
                # if no comment found, (comment_loc= -1), set to length of string
                # to ensure we get everything
                if comment_loc == -1:
                    comment_loc = len(card)
                value = card[10:comment_loc]
                if '.' in value or 'E+' in value.upper() or 'E-' in value.upper():
                    try:
                        value = float(value)
                    except ValueError:
                        # String with periods in it
                        value = convert_to_string_value(value)
                elif "'" in value:
                    value = convert_to_string_value(value)
                else:
                    try:
                        value = int(value)
                    except ValueError:
                        if value.strip() == 'T':
                            value = True
                        elif value.strip() == 'F':
                            value = False
                comment = ''
                if 8 < comment_loc <= len(card):
                    comment = card[comment_loc+2:].lstrip()
                header.append((keyword, value, comment), bottom=True)

        i += 1

    return header


def get_header(fits_file):
    """Opens the specified FITS image or catalog <fits_file> and returns
    the interpreted generic NEOx header dictionary and type of file"""

    header = -1
    cattype = None
    # Open catalog, get header and check fit status
    fits_header, junk_table, cattype = open_fits_catalog(fits_file, header_only=True)
    if fits_header != {} and cattype is not None:
        try:
            header = get_catalog_header(fits_header, cattype)
        except FITSHdrException as e:
            logger.error("Bad header for %s (%s)" % (fits_file, e))
            return -2, None

    return header, cattype


def open_fits_catalog(catfile, header_only=False):
    """Opens a FITS source catalog specified by <catfile> and returns the header,
    table data and catalog type. If [header_only]= is True, only the header is
    returned, and <table> is set to an empty dictionary."""

    header = {}
    table = {}
    cattype = None

    try:
        hdulist = fits.open(catfile)
    except OSError as e:
        logger.error(f"Unable to open FITS catalog {catfile} (Reason={e})")
        return header, table, cattype

    # Verify HDUs first
    try:
        for hdu in hdulist:
            hdu.verify('exception')
    except OSError:
        logger.error(f"Verification of FITS catalog {catfile} failed")
        return header, table, 'CORRUPT'

    if len(hdulist) == 2:
        header = hdulist[0].header
        cattype = 'LCOGT'
        if hdulist[1].header.get('EXTNAME', None) == 'Convolution Kernel Information':
            cattype = 'HOTPANTS'
        if header_only is False:
            table = hdulist[1].data
    elif len(hdulist) == 3 and hdulist[1].header.get('EXTNAME', None) == 'LDAC_IMHEAD':
        # This is a FITS_LDAC catalog produced by SExtractor for SCAMP
        if header_only is False:
            table = hdulist[2].data
        header_array = hdulist[1].data[0][0]
        header = fits_ldac_to_header(header_array)
        cattype = 'FITS_LDAC'
        if 'e92_ldac' in catfile or 'e91_ldac' in catfile:
            # TAL 2022/07/31: Now BANZAI is doing ZPs for (most) frames now,
            # can make all LDACs BANZAI_LDAC type
            cattype = 'BANZAI_LDAC'
        elif 'TELINSTR' in header and 'REGCAT' in header and 'PHOTMODE' in header:
            cattype = 'PHOTPIPE_LDAC'
        elif 'NIGHT' in header and 'CASSPOS' in header and 'NLOOPS' in header and 'LOOP' in header:
            cattype = 'SWOPE_LDAC'
        elif 'PROJID' in header and 'PROCHIST' in header and 'WINDVEL' in header and 'WINDGUST' in header and 'TELESCOP' in header:
            if 'MRO' in header['TELESCOP']:
                cattype = 'MRO_LDAC'
    elif len(hdulist) == 4 or (len(hdulist) == 3 and hdulist[1].header.get('EXTNAME', None) != 'LDAC_IMHEAD'):
        # New BANZAI-format data
        cattype = 'BANZAI'
        try:
            sci_index = hdulist.index_of('SCI')
        except KeyError:
            sci_index = -1
        try:
            cat_index = hdulist.index_of('CAT')
        except KeyError:
            cat_index = -1

        if sci_index != -1:
            header = hdulist[sci_index].header
            if header_only is False:
                if cat_index != -1:
                    table = hdulist[cat_index].data
                else:
                    logger.error("Could not find CAT HDU in file")
        else:
            logger.error("Could not find SCI HDU in file")
    elif len(hdulist) == 1:
        origin = hdulist[0].header.get('origin', None)
        if origin is not None and origin == 'LCO/OCIW':
            cattype = 'SWOPE'
            hdr_name = 'PRIMARY'
        elif origin is not None and origin.startswith('NOAO-IRAF FITS Image Kernel'):
            telescop = hdulist[0].header.get('telescop', None)
            if telescop is not None and telescop == 'MRO 2.4-meter':
                cattype = 'MRO'
                hdr_name = 'PRIMARY'
        else:
            # BANZAI-format after extraction of image
            cattype = 'BANZAI'
            hdr_name = 'SCI'
        try:
            sci_index = hdulist.index_of(hdr_name)
        except KeyError:
            sci_index = -1

        if sci_index != -1:
            header = hdulist[sci_index].header
        else:
            logger.error(f"Could not find {hdr_name} HDU in file")
    else:
        logger.error(f"Unexpected number of catalog HDUs (Expected 1-4, got {len(hdulist)})")

    hdulist.close()

    return header, table, cattype


def convert_value(keyword, value):
    """Routine to perform domain-specific transformation of values read from the
    FITS catalog.
    """

    # Conversion factor for fluxes->magnitude
    FLUX2MAG = 2.5/log(10)
    # Instrument code mapping dictionary
    inst_codes = {'Direct/4Kx4K-4' : 'D4K4', 'MRO2K' : 'MR2K', 'Andor Tech' : 'MR2K'}
    # MRO filter number mapping dictionary
    mro_filter_codes = { '5 1' : 'R',
                         '4 1' : 'V',
                         '2 1' : 'VR'
                       }
    newvalue = value

    if keyword == 'obs_date' or keyword == 'block_start' or keyword == 'block_end' or keyword == 'groupid':
        try:
            newvalue = datetime.strptime(value, '%Y-%m-%dT%H:%M:%S.%f')
        except ValueError:
            try:
                newvalue = datetime.strptime(value, '%Y-%m-%dT%H:%M:%S')
            except ValueError:
                try:
                    # see if it's a Swope-style night desigination
                    obs_night = datetime.strptime(value, '%d%b%Y')
                    obs_night += timedelta(days=1)
                    dark_start, dark_end = determine_darkness_times('304', obs_night, sun_zd=90.5)
                    if keyword == 'block_start':
                        newvalue = dark_start
                    elif keyword == 'block_end':
                        newvalue = dark_end
                except ValueError:
                    try:
                        # see if it's a MRO-style night desigination
                        obs_night = datetime.strptime(value[0:7], 'm%y%m%d')
#                        obs_night += timedelta(days=1)
                        dark_start, dark_end = determine_darkness_times('H01', obs_night, sun_zd=90.5)
                        if keyword == 'block_start':
                            newvalue = dark_start
                        elif keyword == 'block_end':
                            newvalue = dark_end
                        elif keyword == 'groupid':
                            newvalue = obs_night.strftime('%d%b%Y')
                    except ValueError:
                        pass
    elif keyword == 'request_number' or keyword == 'tracking_number':
        try:
            # see if it's a Swope-style night desigination
            obs_night = datetime.strptime(value, '%d%b%Y')
            newvalue = obs_night.strftime("%d%m%Y")
        except ValueError:
            try:
                obs_night = datetime.strptime(value[0:7], 'm%y%m%d')
                if keyword == 'tracking_number':
                    newvalue = obs_night.strftime("MRO-%d%m%Y")
                else:
                    newvalue = obs_night.strftime("%d%m%Y")
            except ValueError:
                pass
    elif keyword == 'instrument':
        newvalue = inst_codes.get(value, value)
    elif keyword == 'filter':
        newvalue = mro_filter_codes.get(value, value)
    elif keyword == 'astrometric_fit_rms':
        # Check for bad cases of '-99/-99' and replace with None
        if value.strip() == '-99/-99':
            newvalue = None
        else:
            try:
                (ra_rms, dec_rms) = value.strip().split('/')
                newvalue = (float(ra_rms) + float(dec_rms)) / 2.0
            except TypeError:
                pass
    elif keyword == 'astrometric_epoch':
        try:
            newvalue = float(value)
        except (TypeError, ValueError):
            newvalue = None
    elif keyword == 'astrometric_catalog':
        if '@' in value:
            newvalue = value.split('@')[0]
    elif keyword == 'obs_ra_err' or keyword == 'obs_dec_err':
        # Turn variance into an error
        newvalue = sqrt(value)
    elif keyword == 'obs_mag':
        try:
            newvalue = -2.5 * log10(value)
        except ValueError:
            logger.warning("Trying to convert a -ve flux to a magnitude")
    elif keyword == 'obs_mag_err':
        try:
            newvalue = FLUX2MAG * (value[0]/value[1])
        except IndexError:
            logger.warning("Need to pass a tuple of (flux error, flux) to compute a magnitude error")
    elif keyword == 'field_center_ra':
        ra = Angle(value, unit=u.hour)
        newvalue = ra.deg
    elif keyword == 'field_center_dec':
        dec = Angle(value, unit=u.deg)
        newvalue = dec.deg
    elif keyword == 'field_width' or keyword == 'field_height':
        try:
            # Calculate width/height by multiplying number of pixels by pixel scale and converting to arcmin
            dimension = (value[0]*value[1])/60.0
            newvalue = "%.4fm" % dimension
        except IndexError:
            logger.warning("Need to pass a tuple of (number of x/y pixels, pixel scale) to compute a width/height")
    elif keyword == 'aperture_radius_pixels':
        # Convert diameter to radius
        newvalue = value / 2.0
    elif keyword == 'aperture_radius_arcsec':
        try:
            # Calculate radius by multiplying radius in pixels by pixel scale
            dimension = value[0]*value[1]
            newvalue = round(dimension, 4)
        except IndexError:
            logger.warning("Need to pass a tuple of (number of radius in pixels, pixel scale) to compute a radius in arcsec")
    elif keyword == 'mu_threshold':
        try:
            # Calculate threshold in magnitudes per sq. arcsec by dividing the
            # threshold counts by pixel area and converting to a magnitude
            newvalue = pow(10, (value[0]/-2.5)) * (value[1]*value[1])
        except IndexError:
            logger.warning("Need to pass a tuple of (threshold in mag per sq. arcsec, pixel scale) to compute a threshold")
        except TypeError:
            logger.warning("Need to pass a tuple of (threshold in mag per sq. arcsec, pixel scale) to compute a threshold")

    return newvalue


def get_catalog_header(catalog_header, catalog_type='LCOGT', debug=False):
    """Look through the FITS catalog header for the concepts we want for which
    the keyword is given in the mapping specified for the [catalog_type]

    The required header items are returned in a dictionary. A FITSHdrException
    is raised if a required keyword is missing or the value of a keyword is
    'UNKNOWN'.
    """

    fixed_values_map = {'<WCCATTYP>'  : '2MASS',  # Hardwire catalog to 2MASS for BANZAI's astrometry.net-based solves
                                                  # (but could be modified based on version number further down)
                        '<ZP>'        : -99,      # Hardwire zeropoint to -99.0 for BANZAI catalogs
                        '<ZPSRC>'     : 'N/A',    # Hardwire zeropoint src to 'N/A' for BANZAI catalogs
                        '<L1ZP>'      : -99,      # Hardwire zeropoint to -99.0 for newer BANZAI catalogs where it's missing e.g. w band
                        '<L1ZPERR>'   : -99,      # Hardwire zeropoint to -99.0 for newer BANZAI catalogs where it's missing e.g. w band
                        '<L1ZPSRC>'   : 'BANZAI', # Hardwire zeropoint src to 'N/A' for newer BANZAI catalogs where it's missing
                        '<WCSRDRES>'  : 0.3,      # Hardwire RMS to 0.3"
                        '<WCSMATCH>'  : -4,       # Hardwire no. of stars matched to 4 (1 quad)
                        '<RLEVEL>'    : 91,       # Hardwire reduction level (mostly old catalogs in the tests)
                        '<L1FWHM>'    : -99,      # May not be present if BANZAI WCS fit fails
                        '<ASTRRMSx>'  : -99.0,    # Astrometric fit rms for PHOTPIPE_LDAC types if we can't convert the 2 headers
                        '<ASTIRMSx>'  : 4,        # (bad) Astrometric fit status for PHOTPIPE_LDAC types if we can't convert the 2 headers
                        '<PROPID>'    : 'SWOPE2022', # Default proposal for Swope data (which has no proposal info in the header)
                        '<SITECODE>'  : '304'
                       }

    header_items = {}
    broken_keywords = []
    if catalog_type == 'LCOGT':
        hdr_mapping, tbl_mapping = oracdr_catalog_mapping()
    elif catalog_type == 'FITS_LDAC':
        hdr_mapping, tbl_mapping = fitsldac_catalog_mapping()
    elif catalog_type == 'BANZAI':
        hdr_mapping, tbl_mapping = banzai_catalog_mapping()
    elif catalog_type == 'BANZAI_LDAC':
        hdr_mapping, tbl_mapping = banzai_ldac_catalog_mapping()
    elif catalog_type == 'PHOTPIPE_LDAC':
        hdr_mapping, tbl_mapping, broken_keywords = photpipe_ldac_catalog_mapping()
    elif catalog_type.startswith('SWOPE'):
        hdr_mapping, tbl_mapping, fixed_values_map = swope_ldac_catalog_mapping(fixed_values_map)
    elif catalog_type.startswith('MRO'):
        hdr_mapping, tbl_mapping, fixed_values_map = mro_ldac_catalog_mapping(fixed_values_map)
    elif catalog_type == 'HOTPANTS':
        hdr_mapping, tbl_mapping = hotpants_catalog_mapping()
    else:
        logger.error("Unsupported catalog mapping: %s", catalog_type)
        return header_items

    # Fix broken keywords first
    if len(broken_keywords) > 0:
        # Some keywords are "general" and have many (and unknown) possible
        # values after the root e.g. `PV1_1, PV1_10` etc. These are indicated
        # with a lowercase 'x' (not possible in FITS) at the end of their entry
        # in the `broken_keywords` list and here we truncate them to the
        # general part.
        general_keys = [key[0:-1] for key in broken_keywords if key[-1] == 'x']
        for fits_keyword in catalog_header:
            convert_to_float = False
            if fits_keyword in broken_keywords:
                convert_to_float = True
            for convert_key in general_keys:
                if convert_key in fits_keyword:
                    convert_to_float = True
                    break
            if convert_to_float is True:
                hdr_value = catalog_header[fits_keyword].replace('/', '').rstrip()
                catalog_header[fits_keyword] = float(hdr_value)

    for item in hdr_mapping:
        fits_keyword = hdr_mapping[item]
        if fits_keyword in catalog_header:
            # Found, extract value
            value = catalog_header[fits_keyword]
            if value == 'UNKNOWN':
                if debug:
                    logger.debug('UNKNOWN value found for %s', fits_keyword)
                raise FITSHdrException(fits_keyword)
            # Convert if necessary
            if item != 'field_width' and item != 'field_height':
                new_value = convert_value(item, value)
            else:
                new_value = value
            header_item = { item: new_value}
            header_items.update(header_item)
        elif fits_keyword[0] == '<' and fits_keyword[-1] == '>':
            header_item = None
            if fits_keyword == '<WCS>':
                # Suppress warnings from newer astropy versions which raise
                # FITSFixedWarning on the lack of OBSGEO-L,-B,-H keywords even
                # though we have OBSGEO-X,-Y,-Z as recommended by the FITS
                # Paper VII standard...
                warnings.simplefilter('ignore', category=FITSFixedWarning)
                try:
                    fits_wcs = WCS(catalog_header)
                except InvalidTransformError:
                    raise NeoException('Invalid WCS solution')
                pixscale = proj_plane_pixel_scales(fits_wcs).mean()
                # Only multiply by 3600 (deg->arcsec) if it's actually a celestial WCS
                if fits_wcs.is_celestial:
                    pixscale *= 3600.0
                else:
                    if 'xbinning' in hdr_mapping and 'PIXSCALE' in fixed_values_map:
                        pixscale = fixed_values_map['PIXSCALE'] * catalog_header[hdr_mapping['xbinning']]
                        # Delete from map to prevent incorrect values being put in later
                        del fixed_values_map['PIXSCALE']
                header_item = {item: round(pixscale, 5), 'wcs' : fits_wcs}
            # See if there is a version of the keyword in the file first
            file_fits_keyword = fits_keyword[1:-1]
            if catalog_header.get(file_fits_keyword, None) is not None:
                value = catalog_header[file_fits_keyword]
                # Convert if necessary
                if item != 'field_width' and item != 'field_height' and item != 'aperture_radius_arcsec':
                    new_value = convert_value(item, value)
                else:
                    new_value = value
                header_item = { item: new_value}
            else:
                if fits_keyword in fixed_values_map:
                    if fits_keyword == "<WCCATTYP>" and (catalog_type == 'BANZAI' or catalog_type == 'BANZAI_LDAC'):
                        # This now needs special handling as the value
                        # is BANZAI version dependent...
                        pipever = catalog_header.get("PIPEVER", None)
                        if pipever is not None:
                            # Determine major and minor version
                            pipe_versions = pipever.split('.')
                            try:
                                major = int(pipe_versions[0])
                                minor = int(pipe_versions[1])
                                astrom_catalog = fixed_values_map[fits_keyword]
                                if major >= 1 or (major == 0 and minor >= 20):
                                    # BANZAI versions after 0.20.0 use GAIA-DR2
                                    astrom_catalog = 'GAIA-DR2'
                                header_item = {item: astrom_catalog}
                            except ValueError:
                                filename = catalog_header['origname'].replace('00.fits', str(catalog_header['rlevel']) + '.fits')
                                logger.warning("Could not extract a pipeline version from " + filename)
                                header_item = {item: fixed_values_map[fits_keyword]}
                    elif fits_keyword == '<ASTRRMSx>' and catalog_type == 'PHOTPIPE_LDAC':
                        # Convert to astrometric fit rms
                        rms = []
                        for axis in range(1,2+1):
                            keyword = fits_keyword[1:].replace('x>', str(axis))
                            rms_value = catalog_header.get(keyword, 0.0)
                            rms.append(rms_value * 3600.0)
                        rms = np.mean(rms)
                        rms_of_fit = fixed_values_map[fits_keyword]
                        if rms > 0:
                            rms_of_fit = rms
                        header_item = {item: rms_of_fit}
                    elif fits_keyword == '<ASTIRMSx>' and catalog_type == 'PHOTPIPE_LDAC':
                        # Convert to astrometric fit status
                        rms = []
                        for axis in range(1,2+1):
                            keyword = fits_keyword[1:].replace('x>', str(axis))
                            rms_value = catalog_header.get(keyword, 0.0)
                            rms.append(rms_value * 3600.0)
                        rms = np.mean(rms)
                        fit_status = fixed_values_map[fits_keyword]
                        if rms > 0 and rms < 1:
                            fit_status = 0
                        else:
                            logger.warning(f"Bad PHOTPIPE fit detected. RMS={rms}")

                        header_item = {item: fit_status}
                    else:
                        header_item = {item: fixed_values_map[fits_keyword]}
            if header_item:
                header_items.update(header_item)
        else:
            raise FITSHdrException(fits_keyword)

    if 'obs_date' in header_items and 'exptime' in header_items:
        try:
            header_items['exptime'] = float(header_items['exptime'])
        except ValueError:
            pass
        header_items['obs_midpoint'] = header_items['obs_date'] + timedelta(seconds=header_items['exptime'] / 2.0)
    # Determine site code
    if 'site_id' in header_items and 'enc_id' in header_items and 'tel_id' in header_items:
        site_code = LCOGT_domes_to_site_codes(header_items['site_id'], header_items['enc_id'], header_items['tel_id'])
        if site_code != 'XXX':
            header_items['site_code'] = site_code
            # del header_items['site_id']
            # del header_items['enc_id']
            # del header_items['tel_id']
        else:
            logger.error("Could not determine site code from %s-%s-%s", header_items['site_id'], header_items['enc_id'], header_items['tel_id'])
    if 'field_width' in header_items and 'field_height' in header_items and 'pixel_scale' in header_items:
        header_items['field_width'] = convert_value('field_width', (header_items['field_width'], header_items['pixel_scale']))
        header_items['field_height'] = convert_value('field_height', (header_items['field_height'], header_items['pixel_scale']))
    if 'aperture_radius_pixels' in header_items and 'pixel_scale' in header_items:
        header_items['aperture_radius_arcsec'] = convert_value('aperture_radius_arcsec', (header_items['aperture_radius_pixels'], header_items['pixel_scale']))
    # SExtractor records at most the first four PHOT_APERTURES as SEXAPED1-4 (diameters, pixels), with
    # unused slots written as 0.0
    recorded = [catalog_header[f'SEXAPED{i}'] for i in range(1, 5) if f'SEXAPED{i}' in catalog_header]
    if recorded:
        header_items['sextractor_aperture_diameters_pixels'] = [float(diameter) for diameter in recorded if diameter > 0]

    return header_items


def subset_catalog_table(fits_table, column_mapping):

    # Turn the fitrec fits_table into an Astropy Table object (Needed before
    # subsetting the columns)
    table = Table(fits_table)

    # Get the list of new columns we want
    new_columns = column_mapping.values()
    # Make a new table containing only the subset of columns we want and return
    # it
    new_table = Table(table.columns[tuple(new_columns)])

    return new_table


def get_catalog_items_old(header_items, table, catalog_type='LCOGT', flag_filter=0):
    """Extract the needed columns specified in the mapping from the FITS
    binary table. Sources with a FLAGS value greater than [flag_filter]
    will not be returned.
    The sources in the catalog are returned as an AstroPy Table containing
    the subset of columns specified in the table mapping."""

    if catalog_type == 'LCOGT':
        hdr_mapping, tbl_mapping = oracdr_catalog_mapping()
    elif catalog_type == 'FITS_LDAC':
        hdr_mapping, tbl_mapping = fitsldac_catalog_mapping()
    elif catalog_type == 'BANZAI':
        hdr_mapping, tbl_mapping = banzai_catalog_mapping()
    elif catalog_type == 'BANZAI_LDAC':
        hdr_mapping, tbl_mapping = banzai_ldac_catalog_mapping()
    else:
        logger.error("Unsupported catalog mapping: %s", catalog_type)
        return None

    # Check if all columns exist first
    for column in tbl_mapping.values():
        if column not in table.names:
            raise FITSTblException(column)

    new_table = subset_catalog_table(table, tbl_mapping)
    # Rename columns
    for new_name in tbl_mapping:
        new_table.rename_column(tbl_mapping[new_name], new_name)

    # Create a new output table (it will likely be shorter due to filtering
    # on flags value)
    out_table = Table(dtype=new_table.dtype)

    for source in new_table:
        source_items = {}
        if 'flags' in tbl_mapping and source['flags'] <= flag_filter:

            for item in tbl_mapping:
                value = source[item]
                # Don't convert magnitude or magnitude error yet
                if 'obs_mag' not in item:
                    new_value = convert_value(item, value)
                else:
                    new_value = value
                new_column = {item : new_value}
                source_items.update(new_column)
            # Convert flux error and flux to magnitude error and magnitude (needs to be this order as
            # the flux is needed for the magnitude error.
            # If a good zeropoint is available from the header, add that too.
            source_items['obs_mag_err'] = convert_value('obs_mag_err', (source_items['obs_mag_err'], source_items['obs_mag']))
            source_items['obs_mag'] = convert_value('obs_mag', source_items['obs_mag'])
            # Convert MU_THRESHOLD (in magnitudes per sq. arcsec) into a THRESHOLD
            # in counts
            if 'threshold' in tbl_mapping and 'MU_' in tbl_mapping['threshold'].upper():
                source_items['threshold'] = convert_value('mu_threshold', (source_items['threshold'], header_items['pixel_scale']))
            if header_items.get('zeropoint', -99) != -99:
                source_items['obs_mag'] += header_items['zeropoint']
            out_table.add_row(source_items)
    return out_table


def get_catalog_items_new(header_items, table, catalog_type='LCOGT', flag_filter=0, neg_flux_mask=True):
    """Extract the needed columns specified in the mapping from the FITS
    binary table. Sources with a FLAGS value greater than [flag_filter]
    will not be returned.
    If [neg_flux_mask] is True (the default), then sources with -ve flux will
    be removed from the returned table.
    Fluxes are converted to intensity (flux/second) by dividing by the exposure
    time (from `header_items['exptime']) and then to magnitudes and then the
    zeropoint is applied (if valid).
    The sources in the catalog are returned as an AstroPy Table containing
    the subset of columns specified in the table mapping."""

    if catalog_type == 'LCOGT':
        hdr_mapping, tbl_mapping = oracdr_catalog_mapping()
    elif catalog_type == 'FITS_LDAC':
        hdr_mapping, tbl_mapping = fitsldac_catalog_mapping()
    elif catalog_type == 'BANZAI':
        hdr_mapping, tbl_mapping = banzai_catalog_mapping()
    elif catalog_type == 'BANZAI_LDAC':
        hdr_mapping, tbl_mapping = banzai_ldac_catalog_mapping()
    elif catalog_type == 'PHOTPIPE_LDAC':
        hdr_mapping, tbl_mapping, broken_keywords = photpipe_ldac_catalog_mapping()
    elif catalog_type.startswith('SWOPE'):
        hdr_mapping, tbl_mapping, fixed_map = swope_ldac_catalog_mapping()
    elif catalog_type.startswith('MRO'):
        hdr_mapping, tbl_mapping, fixed_map = mro_ldac_catalog_mapping()
    elif catalog_type == 'HOTPANTS':
        hdr_mapping, tbl_mapping = hotpants_catalog_mapping()
    else:
        logger.error("Unsupported catalog mapping: %s", catalog_type)
        return None

    # Check if all columns exist first
    for column in tbl_mapping.values():
        if column not in table.names:
            raise FITSTblException(column)

    new_table = subset_catalog_table(table, tbl_mapping)
    # Rename columns
    for new_name in tbl_mapping:
        new_table.rename_column(tbl_mapping[new_name], new_name)

    # Filter on flags first
    if 'flags' in tbl_mapping:
        size_before = len(new_table)
        new_table = new_table[new_table['flags'] <= flag_filter]
        size_after = len(new_table)
        logger.debug("Filtered table. Number of sources {}->{}".format(size_before, size_after))

    # Filter out -ve fluxes
    if neg_flux_mask and 'obs_mag' in new_table.colnames:
        good_flux_mask = new_table['obs_mag'] > 0.0
        if len(good_flux_mask.shape) == 2:
            good_flux_mask = good_flux_mask.any(axis=1)
        new_table = new_table[good_flux_mask]
    # Convert columns
    if 'obs_ra_err' in tbl_mapping and 'obs_dec_err' in tbl_mapping:
        new_table['obs_ra_err'] = np.sqrt(new_table['obs_ra_err'])
        new_table['obs_dec_err'] = np.sqrt(new_table['obs_dec_err'])
    if 'obs_mag' in new_table.colnames and 'obs_mag_err' in new_table.colnames:
        FLUX2MAG = 2.5/log(10)
        new_table['obs_mag_err'] = FLUX2MAG * (new_table['obs_mag_err'] / new_table['obs_mag'])
        warnings.simplefilter("ignore", RuntimeWarning)
        new_table['obs_mag'] = -2.5 * np.log10(new_table['obs_mag'] / header_items['exptime'])
    if 'threshold' in tbl_mapping and 'MU_' in tbl_mapping['threshold'].upper():
        scale = header_items['pixel_scale'] * header_items['pixel_scale']
        new_table['threshold'] = np.power(10, (new_table['threshold']/-2.5)) * scale
    if header_items.get('zeropoint', -99) != -99 and 'obs_mag' in new_table.colnames:
#        print(f"Applying zeropoint of {header_items['zeropoint']}")
        new_table['obs_mag'] += header_items['zeropoint']

    return new_table


def update_ldac_catalog_wcs(fits_image_file, fits_catalog, overwrite=True):
    """Updates the world co-ordinates (ALPHA_J2000, DELTA_J2000) in a FITS LDAC
    catalog <fits_catalog> with a new WCS read from a FITS image
    <fits_image_file>.
    The transformation is done using the CCD XWIN_IMAGE, YWIN_IMAGE values
    passed through astropy's all_pix2world().
    """

    needed_cols = ['ccd_x', 'ccd_y', 'obs_ra', 'obs_dec']
    status = 0
    # Open FITS image and extract WCS
    try:
        header = fits.getheader(fits_image_file)
        new_wcs = WCS(header)
    except OSError as e:
        logger.error("Error reading WCS from %s. Error was: %s" % (fits_image_file, e))
        return -1
    if header.get('WCSERR', 99) > 0:
        logger.error("Bad value of WCSERR in the header indicating bad fit")
        return -2

    # Extract FITS LDAC catalog
    try:
        hdulist = fits.open(fits_catalog)
    except OSError as e:
        logger.error("Unable to open FITS catalog %s (Reason=%s)" % (fits_catalog, e))
        return -3
    if len(hdulist) != 3:
        logger.error("Unable to open FITS catalog %s (Reason=%s)" % (fits_catalog, "No LDAC table found"))
        return -3
    if len(hdulist) > 2 and hdulist[1].header.get('EXTNAME', None) != 'LDAC_IMHEAD':
        logger.error("Unable to open FITS catalog %s (Reason=%s)" % (fits_catalog, "No LDAC table found"))
        return -3

    tbl_table = hdulist[2].data

    hdr_mapping, tbl_mapping = fitsldac_catalog_mapping()
    # Check if all columns exist first
    for column in needed_cols:
        if tbl_mapping[column] not in tbl_table.names:
            raise FITSTblException(column)

    # Pull out columns as arrays
    ccd_x = tbl_table[tbl_mapping['ccd_x']]
    ccd_y = tbl_table[tbl_mapping['ccd_y']]

    new_ra, new_dec = new_wcs.all_pix2world(ccd_x, ccd_y, 1)

    tbl_table[tbl_mapping['obs_ra']] = new_ra
    tbl_table[tbl_mapping['obs_dec']] = new_dec

    # Write out new catalog file
    new_fits_catalog = fits_catalog
    to_overwrite = True
    if overwrite is not True:
        new_fits_catalog += '.new'
        to_overwrite = False
    hdulist.writeto(new_fits_catalog, checksum=True, overwrite=to_overwrite)
    return status


def remove_corrupt_catalog(catfile):
    """Removes the corrupted file <catfile> from disk and from the DB (if able).
    Returns a tuple of whether the disk files was removed (True/False) and the
    number of db records deleted (or -1 if the Frame wasn't found in the db)
    """

    removed = False
    try:
        os.unlink(catfile)
        logger.warning(f'Removed corrupted file {catfile}')
        removed = True
    except OSError as e:
        logger.error(f'Unable to remove corrupted {catfile}')

    num_deleted = 0
    fileroot = os.path.basename(catfile)
    split_loc = fileroot.rfind('-e9')
    if split_loc > 0:
        fileroot = fileroot[:split_loc]
    try:
        frames = Frame.objects.filter(filename__startswith=fileroot, \
            frametype__in=(Frame.BANZAI_LDAC_CATALOG, Frame.FITS_LDAC_CATALOG))
        # No way will this ever end badly...
        num_deleted, types_deleted = frames.delete()
        logger.info(f'Deleted Frames {frames}')
    except Frame.DoesNotExist:
        logger.warning(f'Unable to delete DB records associated with {fileroot}')
        num_deleted = -1

    return removed, num_deleted

def extract_catalog(catfile, catalog_type=None, flag_filter=0, new=True, remove=False):
    """High-level routine to read LCOGT FITS catalogs from <catfile>.
    If [catalog_type] is not None, it will be used to override the type returned
    from `open_fits_catalog()`.
    This returns a dictionary of needed header items and an AstroPy table of
    the sources that pass the [flag_filter] cut-off or None if the file could
    not be opened. If [remove]=True, then if the <catfile> fails header
    verification in open_fits_catalog(), it will be deleted here."""

    header = table = None
    fits_header, fits_table, cattype = open_fits_catalog(catfile)

    if cattype == 'CORRUPT' and remove is True:
        removed, num_db_deleted = remove_corrupt_catalog(catfile)
        remove_str = 'was not'
        if removed:
            remove_str = 'was'
        logger.warning(f'Corrupt {catfile} {remove_str} removed from disk. {num_db_deleted} Frame records removed from DB')

    if len(fits_header) != 0 and len(fits_table) != 0:
        if catalog_type is None:
            catalog_type = cattype
        header = get_catalog_header(fits_header, catalog_type)
        # get_catalog_items() is the slow part
        if new:
            table = get_catalog_items_new(header, fits_table, catalog_type, flag_filter)
        else:
            table = get_catalog_items_old(header, fits_table, catalog_type, flag_filter)

        # Update FWHM if bad value
        if header.get('fwhm', -99) == -99 and header.get('pixel_scale', None) is not None:
            new_fwhm = determine_fwhm(header, table)
            if new_fwhm is not None:
                logger.info(f"Updating FWHM to {new_fwhm:.4f} from table")
                header['fwhm'] = new_fwhm
    return header, table

def read_sextractor_apertures(config_file):
    """Reads the PHOT_APERTURES (aperture diameters, pixels, in FLUX_APER column order) from the
    SExtractor config <config_file>, together with which of them the zeropoint is fitted to. That is
    given by a `#NEOX_ZP_APERTURE <diameter>` comment line (SExtractor ignores it) naming one of the
    PHOT_APERTURES values; a config with a single aperture needs no such line.
    Returns (diameters, zp_index). A NeoException is raised if the config has no PHOT_APERTURES,
    several apertures but no marker line, or a marker that is not one of the apertures."""

    diameters = None
    zp_diameter = None
    with open(config_file) as fh:
        for line in fh:
            line = line.strip()
            if line.startswith('PHOT_APERTURES'):
                values = line[len('PHOT_APERTURES'):].split('#')[0]
                diameters = [float(value) for value in values.split(',') if value.strip()]
            elif line.startswith('#'):
                words = line.lstrip('#').split()
                if len(words) >= 2 and words[0] == ZP_APERTURE_MARKER:
                    zp_diameter = float(words[1])

    if not diameters:
        raise NeoException(f"No PHOT_APERTURES in {config_file}")
    if zp_diameter is None:
        if len(diameters) == 1:
            return diameters, 0
        raise NeoException(f"{config_file} has {len(diameters)} PHOT_APERTURES but no #{ZP_APERTURE_MARKER} line saying which one the zeropoint is fitted to")
    for index, diameter in enumerate(diameters):
        if isclose(diameter, zp_diameter, abs_tol=1e-6):
            return diameters, index
    raise NeoException(f"#{ZP_APERTURE_MARKER} {zp_diameter} in {config_file} is not one of its PHOT_APERTURES {diameters}")


def determine_fwhm(header, table):
    """Determines the median FWHM for the <table> from the `fwhm` column if it exists
    or from `major/minor_axis` columns if it doesn't
    The FWHM is multiplied by the pixel scale from <header> before being returned."""

    fwhm = None

    # Filter to FLAGS==0 if not done already
    sources = table[table['flags'] == 0]

    # Extract fwhm column if present
    if 'fwhm' in sources.colnames:
        # Mask out sources with FWHM = 0.0
        mask = sources['fwhm'] > 0
        fwhms = sources[mask]['fwhm']
    elif 'major_axis' in sources.colnames and 'minor_axis' in sources.colnames:
        # This came from gaia_astrometry_service
        # (https://github.com/LCOGT/gaia-astrometry.net-service/blob/08eca63e753240395756835c5166d798bbacccad/gaia_astrometry_service/catalog.py)
        # provenance unknown...
        fwhms = 2.0 * (np.log(2) * (sources['major_axis'] ** 2.0 + sources['minor_axis'] ** 2.0)) ** 0.5
    else:
        fwhms = []
    if len(fwhms) > 0:
        fwhm = np.nanmedian(fwhms)
        fwhm = fwhm * header.get('pixel_scale', 1.0)

    return fwhm

def update_zeropoint(header, table, avg_zeropoint, std_zeropoint, include_zperr=True, zp_aperture_pix=None):

    delta_zp = avg_zeropoint
    if header['zeropoint'] > 0:
        avg_zeropoint = header['zeropoint'] + avg_zeropoint
    header['zeropoint'] = avg_zeropoint
    header['zeropoint_err'] = std_zeropoint
    header['zeropoint_src'] = 'py_zp_cvc-V0.2.1'
    # Record the radius of the aperture the zeropoint was fitted with. [zp_aperture_pix] is what the
    # caller fitted (ZeropointProcessPipeline.do_pipeline); without it, a single-aperture catalog's
    # obs_mag is SExtractor's first fixed aperture, SEXAPED1 (image headers have none, so it can be
    # absent). A multi-aperture catalog has a 2-D obs_mag fitted at one column, which SEXAPED1 does
    # not describe: leave the aperture unrecorded rather than wrong.
    multi_aperture = 'obs_mag' in table.colnames and table['obs_mag'].ndim == 2
    if zp_aperture_pix is not None:
        header['zeropoint_aperture_pixels'] = zp_aperture_pix
    elif 'aperture_radius_pixels' in header and not multi_aperture:
        header['zeropoint_aperture_pixels'] = header['aperture_radius_pixels']

    for source in table:
        source['obs_mag'] += delta_zp
        # source['obs_mag_err'] = sqrt(((source['obs_mag_err']/source['obs_mag'])**2.0) + ((header['zeropoint_err']/header['zeropoint'])**2.0))
        if include_zperr is True:
            source['obs_mag_err'] = sqrt((source['obs_mag_err']**2.0) + (header['zeropoint_err']**2.0))

    return header, table


def determine_original_name(fits_file):
    """Determines the ORIGNAME for the FITS file <fits_file>.
    This is pretty disgusting and a sign we are probably doing something wrong
    and should store the true filename but at least it's contained to one place
    now..."""
    fits_file_orig = fits_file
    if 'e90.fits' in os.path.basename(fits_file):
        fits_file_orig = os.path.basename(fits_file.replace('e90.fits', 'e00.fits'))
    elif 'e10.fits' in os.path.basename(fits_file):
        fits_file_orig = os.path.basename(fits_file.replace('e10.fits', 'e00.fits'))
    elif 'e91.fits' in os.path.basename(fits_file):
        fits_file_orig = os.path.basename(fits_file.replace('e91.fits', 'e00.fits'))
    elif 'e92.fits' in os.path.basename(fits_file):
        fits_file_orig = os.path.basename(fits_file.replace('e92.fits', 'e00.fits'))
    elif 'e11.fits' in os.path.basename(fits_file):
        fits_file_orig = os.path.basename(fits_file.replace('e11.fits', 'e00.fits'))
    return fits_file_orig


def find_block_for_frame(catfile):
    """Try and find a Block for the original passed <catfile> filename (new style with
    filename directly stored in the DB. If that fails, try and determine the filename
    that would have been stored with the ORIGNAME.
    Returns the Block if found, None otherwise."""

    # try and find Frame does for the fits catfile with a non-null block
    try:
        # Swope filenames are non-unique so need extra info from the header
        if os.path.basename(catfile).startswith('rccd'):
            header, cattype = get_header(catfile)
            frame = Frame.objects.get(filename=os.path.basename(catfile), block__request_number=header['request_number'])
        else:
            frame = Frame.objects.get(filename=os.path.basename(catfile), block__isnull=False)
    except Frame.MultipleObjectsReturned:
        logger.error("Found multiple versions of fits frame %s pointing at multiple blocks" % os.path.basename(catfile))
        return None
    except Frame.DoesNotExist:
        # Try and find the Frame under the original name (old-style)
        fits_file_orig = determine_original_name(catfile)
        try:
            frame = Frame.objects.get(filename=fits_file_orig, block__isnull=False)
        except Frame.MultipleObjectsReturned:
            logger.error("Found multiple versions of fits frame %s pointing at multiple blocks" % fits_file_orig)
            return None
        except Frame.DoesNotExist:
            logger.error("photometrics.catalog_subs: Frame entry for fits file %s does not exist" % fits_file_orig)
            return None
    return frame.block


def update_frame_zeropoint(header, ast_cat_name, phot_cat_name, frame_filepath, frame_type):
    """update the Frame zeropoint, astrometric fit, astrometric catalog
    and photometric catalog used.
    <frame_filepath> can be a full path or a bare filename. The Block is found
    via find_block_for_frame(), which needs to read the header of Swope (rccd*)
    frames since their filenames repeat between nights; if no Block is found,
    the Frame is matched on filename alone."""

    frame_filename = os.path.basename(frame_filepath)
    frame = None
    block = None
    if os.path.exists(frame_filepath) or not frame_filename.startswith('rccd'):
        block = find_block_for_frame(frame_filepath)
    frame_query = {'filename': frame_filename, 'block__isnull': False}
    if block is not None:
        frame_query['block'] = block
    # if a Frame exists for the file, update the zeropoint,
    # astrometric catalog, rms_of_fit, nstars_in_fit, and
    # photometric catalog in the Frame
    try:
        frame = Frame.objects.get(**frame_query)
        logger.info(f"update_frame_zeropoint: Updating existing Frame {frame_filename}")
        frame.fwhm = header.get('fwhm', frame.fwhm)
        frame.wcs = header.get('wcs', frame.wcs)
        frame.zeropoint = header['zeropoint']
        frame.zeropoint_err = header['zeropoint_err']
        frame.zeropoint_src = header['zeropoint_src']
        frame.color_used = header.get('color_used', '')
        frame.color = header.get('color', -99.0)
        frame.color_err = header.get('color_err', -99.0)
        frame.rms_of_fit = header['astrometric_fit_rms']
        frame.nstars_in_fit = header['astrometric_fit_nstars']
        frame.astrometric_catalog = header.get('astrometric_catalog', ast_cat_name)
        frame.astrometric_epoch = header.get('astrometric_epoch', frame.astrometric_epoch)
        frame.photometric_catalog = header.get('photometric_catalog', phot_cat_name)
        frame.save()
    except Frame.MultipleObjectsReturned:
        logger.error("Multiple frames found")
    except Frame.DoesNotExist:
        if frame_type == Frame.NEOX_RED_FRAMETYPE:
            prior_frame_filename = frame_filename.replace('e92.fits', 'e91.fits')
            logger.info(f"update_frame_zeropoint: Creating new NEOX_RED Frame {frame_filename} (prior filename: {prior_frame_filename})")
            try:
                prior_frame = Frame.objects.get(filename=prior_frame_filename, frametype=Frame.BANZAI_RED_FRAMETYPE)
                block = prior_frame.block
            except Frame.DoesNotExist:
                logger.error(f"Couldn't find prior frame {prior_frame_filename}")
                block = None
            except Frame.MultipleObjectsReturned:
                logger.error(f"Found multiple prior frames for {prior_frame_filename}")
                block = None
            if block is not None:
                frame_params = {    'sitecode':header['site_code'],
                                    'instrument':header['instrument'],
                                    'filter':header['filter'],
                                    'filename':frame_filename,
                                    'exptime':header['exptime'],
                                    'midpoint':header['obs_midpoint'],
                                    'block': block,
                                    'quality' : header.get('quality', ' '),
                                    'zeropoint':header['zeropoint'],
                                    'zeropoint_err':header['zeropoint_err'],
                                    'zeropoint_src':header['zeropoint_src'],
                                    'color_used' : header.get('color_used', ''),
                                    'color' : header.get('color', -99.0),
                                    'color_err' : header.get('color_err', -99.0),
                                    'fwhm' : header['fwhm'],
                                    'frametype' : frame_type,
                                    'rms_of_fit' : header['astrometric_fit_rms'],
                                    'nstars_in_fit' : header['astrometric_fit_nstars'],
                                    'wcs' : header['wcs'],
                                    'astrometric_catalog' : ast_cat_name,
                                    'astrometric_epoch' : header.get('astrometric_epoch'),
                                    'photometric_catalog' : phot_cat_name
                                }

                frame = Frame.objects.create(**frame_params)

    return frame

def read_reference_frame_header(reffile):
    """Reads FITS header of a passed SWarp reference frame <reffile> and returns a dict suitable for use
    with Frame.objects.create

    :param reffile: _description_
    :type reffile: str
    :return: _description_
    :rtype: dict
    """

    from photometrics.pds_subs import split_filename
    params = {}

    try:
        header = fits.getheader(reffile)

        # Simple 1 to 1 mappings
        params['exptime'] = header['EXPTIME']
        params['filename'] = os.path.basename(reffile)
        params['filter'] = header['L1FILTER']
        params['frametype'] = Frame.REFERENCE_FRAMETYPE
        params['fwhm'] = header['FWHMMDIN']
        params['zeropoint'] = header['FLXSCLZP']
        params['zeropoint_err'] = None
        params['zeropoint_src'] = None
        # Harder things
        params['midpoint'] = mjd_utc2datetime(header['MJD-OBS']) + timedelta(seconds=header['EXPTIME'] / 2.0)
        file_chunks = split_filename(header['FILE0001'])
        params['instrument'] = file_chunks['instrument']
        params['sitecode'] = LCOGT_domes_to_site_codes(file_chunks['site'], 'clma', file_chunks['tel_class'] + 'a')
    except OSError:
        logger.warning(f"Couldn't read from {reffile}")

    return params

@timeit
def store_catalog_sources(catfile, catalog_type='LCOGT', std_zeropoint_tolerance=0.1, phot_cat_name="UCAC4", ast_cat_name="2MASS"):

    num_new_frames_created = 0
    num_in_table = 0
    num_sources_created = 0

    # read the catalog file. Allow removal of corrupted LDAC files.
    start = time.time()
    header, table = extract_catalog(catfile, catalog_type, remove=True)
    end = time.time()
    logger.debug("TIME: extract_catalog took {:.1f} seconds".format(end-start))

    if header and table:

        # check for good zeropoints
        if header.get('zeropoint', -99) == -99 or header.get('zeropoint_err', -99) == -99:
            # if bad, determine new zeropoint
            logger.debug("Refitting zeropoint, tolerance set to {}".format(std_zeropoint_tolerance))
            start = time.time()
            if '2m0' in header.get('framename', ''):
                rmag_limit = '<=18.0'
            else:
                rmag_limit = '<=16.5'
            header, table, cat_table, cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, phot_cat_name = call_cross_match_and_zeropoint((header, table), std_zeropoint_tolerance, phot_cat_name, rmag_limit=rmag_limit)
            end = time.time()
            logger.debug("TIME: compute_zeropoint took {:.1f} seconds".format(end-start))
            logger.debug("New zp={} {} {} {}".format(avg_zeropoint, std_zeropoint, count, num_in_calc))
            # if crossmatch is good, update new zeropoint
            if std_zeropoint < std_zeropoint_tolerance:
                logger.debug("Got good zeropoint - updating header")
                header, table = update_zeropoint(header, table, avg_zeropoint, std_zeropoint)

                # get the fits filename from the catfile in order to get the Block from the Frame
                if 'e90_cat.fits' in os.path.basename(catfile):
                    fits_file = os.path.basename(catfile.replace('e90_cat.fits', 'e90.fits'))
                if 'e91_ldac.fits' in os.path.basename(catfile):
                    fits_file = os.path.basename(catfile.replace('e91_ldac.fits', 'e91.fits'))
                elif 'e10_cat.fits' in os.path.basename(catfile):
                    fits_file = os.path.basename(catfile.replace('e10_cat.fits', 'e10.fits'))
                elif 'e11_ldac.fits' in os.path.basename(catfile):
                    fits_file = os.path.basename(catfile.replace('e11_ldac.fits', 'e11.fits'))
                elif 'e92_ldac.fits' in os.path.basename(catfile):
                    fits_file = os.path.basename(catfile.replace('e92_ldac.fits', 'e91.fits'))
                elif 'e12_ldac.fits' in os.path.basename(catfile):
                    fits_file = os.path.basename(catfile.replace('e12_ldac.fits', 'e11.fits'))
                else:
                    fits_file = os.path.basename(catfile)

                # update the zeropoint computed above in the FITS file Frame
                frame = update_frame_zeropoint(header, ast_cat_name, phot_cat_name, frame_filepath=fits_file, frame_type=Frame.SINGLE_FRAMETYPE)

                # update the zeropoint computed above in the CATALOG file Frame
                frame_cat = update_frame_zeropoint(header, ast_cat_name, phot_cat_name, frame_filepath=os.path.basename(catfile), frame_type=Frame.BANZAI_LDAC_CATALOG)

                # store the CatalogSources
                num_sources_created, num_in_table = get_or_create_CatalogSources(table, frame)
            else:
                logger.warning("Didn't get good zeropoint - not updating header")
    else:
        logger.warning("Could not open %s" % catfile)

    return num_sources_created, num_in_table


def get_or_create_CatalogSources(table, frame, header={}):

    num_sources_created = 0

    num_in_table = len(table)
    num_cat_sources = CatalogSources.objects.filter(frame=frame).count()
    multi_aperture = num_in_table > 0 and table['obs_mag'].ndim == 2
    if multi_aperture:
        # Ingest the column the zeropoint was fitted to, at the radius it was fitted with; both are
        # set by the zeropoint stage (ZeropointProcessPipeline.do_pipeline) from the SExtractor
        # config beside the catalog, as the catalog itself only records its first four apertures
        try:
            flux_aper_index = header['zp_aperture_index']
            multi_aper_size = header['zeropoint_aperture_pixels'] * header['pixel_scale']
        except KeyError as e:
            raise NeoException(f"Multi-aperture catalog for {frame.filename} but the header has no {e} (set by the zeropoint stage)")
    if num_cat_sources == 0:
        new_sources = []
        for source in table:
            if multi_aperture:
                # Array of fluxes/mags
                obs_mag = source['obs_mag'][flux_aper_index]
                obs_mag_err = source['obs_mag_err'][flux_aper_index]
                aper_size = multi_aper_size
            else:
                obs_mag = source['obs_mag']
                obs_mag_err = source['obs_mag_err']
                aper_size = header.get('aperture_radius_arcsec', 1.0)
            new_source = CatalogSources(frame=frame, obs_x=source['ccd_x'], obs_y=source['ccd_y'],
                                        obs_ra=source['obs_ra'], obs_dec=source['obs_dec'], obs_mag=obs_mag,
                                        err_obs_ra=source['obs_ra_err'], err_obs_dec=source['obs_dec_err'],
                                        err_obs_mag=obs_mag_err, background=source['obs_sky_bkgd'],
                                        major_axis=source['major_axis'], minor_axis=source['minor_axis'],
                                        position_angle=source['ccd_pa'], ellipticity=1.0-(source['minor_axis']/source['major_axis']),
                                        aperture_size=aper_size, flags=source['flags'], flux_max=source['flux_max'], threshold=source['threshold'])
            new_sources.append(new_source)
        try:
            with transaction.atomic():
                CatalogSources.objects.bulk_create(new_sources, batch_size=200)
        except:
            CatalogSources.objects.bulk_create(new_sources)
        num_sources_created = len(new_sources)
    elif num_in_table != num_cat_sources:
        for source in table:
            if multi_aperture:
                # Array of fluxes/mags
                obs_mag = source['obs_mag'][flux_aper_index]
                obs_mag_err = source['obs_mag_err'][flux_aper_index]
                aper_size = multi_aper_size
            else:
                obs_mag = source['obs_mag']
                obs_mag_err = source['obs_mag_err']
                aper_size = header.get('aperture_radius_arcsec', 3.0)
            source_params = {   'frame': frame,
                                'obs_x': source['ccd_x'],
                                'obs_y': source['ccd_y'],
                                'obs_ra': source['obs_ra'],
                                'obs_dec': source['obs_dec'],
                                'obs_mag': obs_mag,
                                'err_obs_ra': source['obs_ra_err'],
                                'err_obs_dec': source['obs_dec_err'],
                                'err_obs_mag': obs_mag_err,
                                'background': source['obs_sky_bkgd'],
                                'major_axis': source['major_axis'],
                                'minor_axis': source['minor_axis'],
                                'position_angle': source['ccd_pa'],
                                'ellipticity': 1.0-(source['minor_axis']/source['major_axis']),
                                'aperture_size': aper_size,
                                'flags': source['flags'],
                                'flux_max': source['flux_max'],
                                'threshold': source['threshold']
                            }
            cat_src, created = CatalogSources.objects.get_or_create(**source_params)
            if created is True:
                num_sources_created += 1
    else:
        logger.info("Number of sources in catalog match number in DB; skipping")

    return num_sources_created, num_in_table


def make_source_measurements_from_table(phot_table):
    """Creates SourceMeasurements from the passed <phot_table> of aperture photometry
    results from e.g. perform_aper_photometry(). This is analagous to the
    CatalogSource->SourceMeasurement transfer and persistence performed in
    lightcurve_extraction.make_source_measurement() but for photometry of
    DIA-subtracted frames for which no Source Extractor source catalog is
    available.

    Returns the number of SourceMeasurement objects created."""

    num_created = 0
    for row in phot_table:
        frame_filename = os.path.basename(row['path to frame'])
        frames = Frame.objects.filter(filename=frame_filename, frametype=Frame.NEOX_SUB_FRAMETYPE)
        if frames.count() == 1 and row['RA'] is not None:
            frame = frames[0]
            body = frame.block.body
            source_params = { 'body' : body,
                      'frame' : frame,
                      # XXX These need to be either added to the table or converted
                      # from x/ycenter via Frame.wcs
                      'obs_ra' : row['RA'],
                      'obs_dec' : row['DEC'],
                      'obs_mag' : row['mag'],
                      'err_obs_ra' : None,      # No idea what to use for this on aperture photometry... Don't think photutils produces moments
                      'err_obs_dec' : None,
                      'err_obs_mag' : row['magerr'],
                      'astrometric_catalog' : frame.astrometric_catalog,
                      'photometric_catalog' : frame.photometric_catalog,
                      'aperture_size' : row['aperture radius'],
                      'snr' : 1.0 / row['magerr'],
                      'flags' : frame.quality # Inherit Frame's quality in absence of anything better
                    }
            source, created = SourceMeasurement.objects.get_or_create(**source_params)
            if created is True:
                num_created += 1
    return num_created


def make_sext_dict(catsrc, num_iter):
    """create a dictionary of needed parameters
    for the .sext file creation needed for mtdlink"""
    sext_params = { 'number': num_iter,
                    'obs_x': catsrc.obs_x,
                    'obs_y': catsrc.obs_y,
                    'obs_mag': catsrc.obs_mag,
                    'theta': catsrc.position_angle,
                    'elongation': catsrc.make_elongation(),
                    'fwhm': catsrc.make_fwhm(),
                    'flags': catsrc.flags,
                    'deltamu': catsrc.make_mu_threshold()-catsrc.make_mu_max(),
                    'flux': catsrc.make_flux(),
                    'area': catsrc.make_area(),
                    'ra': catsrc.obs_ra,
                    'dec': catsrc.obs_dec
                  }

    return sext_params


def make_sext_file_line(sext_params):
    """format the print line for the .sext files
    needed for mtdlink"""

    print_format = "      %4i   %8.3f   %8.3f  %7.4f %6.1f    %8.3f     %5.2f   %1i  %4.2f   %12.1f   %3i %9.5f %9.5f"

    sext_line = print_format % (sext_params['number'], sext_params['obs_x'], sext_params['obs_y'], sext_params['obs_mag'],
                                sext_params['theta'], sext_params['elongation'], sext_params['fwhm'], sext_params['flags'],
                                sext_params['deltamu'], sext_params['flux'], sext_params['area'], sext_params['ra'], sext_params['dec'])

    return sext_line


def determine_image_for_catalog(new_catalog):
    """Determines the originating FITS filename for the passed catalog name,
    allowing correct naming for the corresponding .sext file"""
    if 'e92_ldac.fits' in new_catalog or 'e12_ldac.fits' in new_catalog:
        real_fits_filename = os.path.basename(new_catalog).replace('2_ldac.fits', '2.fits')
        fits_filename_path = new_catalog.replace('2_ldac.fits', '2.fits')
    elif '_ldac.fits' in new_catalog:
        real_fits_filename = os.path.basename(new_catalog).replace('_ldac.fits', '.fits')
        fits_filename_path = new_catalog.replace('_ldac.fits', '.fits')
    elif '_cat.fits' in new_catalog:
        real_fits_filename = os.path.basename(new_catalog).replace('_cat.fits', '.fits')
        fits_filename_path = new_catalog.replace('_cat.fits', '.fits')
    else:
        real_fits_filename = os.path.basename(new_catalog)
        fits_filename_path = new_catalog

    return real_fits_filename, fits_filename_path


def make_sext_dict_list(new_catalog, catalog_type, edge_trim_limit=75.0):
    """create a list of dictionary entries for
    creating the .sext files needed for mtdlink"""

    sext_dict_list = []

    # get correct fits filename for naming .sext file
    real_fits_filename, fits_filename_path = determine_image_for_catalog(new_catalog)

    # May need to filter objects within 5 pixels of frame edge as does in cleansex.tcl
    try:
        frame = Frame.objects.get(filename=real_fits_filename)
        edge_trim_limit, num_x_pixels, num_y_pixels = get_trim_limit(frame, edge_trim_limit)
    except Frame.MultipleObjectsReturned:
        logger.error("Found multiple versions of fits frame %s pointing at multiple blocks" % real_fits_filename)
        return -3, -3
    except Frame.DoesNotExist:
        logger.error("catalog_subs: Frame entry for fits file %s does not exist" % real_fits_filename)
        return -3, -3
    sources = CatalogSources.objects.filter(frame__filename=real_fits_filename, obs_mag__gt=0.0, obs_x__gt=edge_trim_limit,
                                            obs_x__lt=num_x_pixels-edge_trim_limit, obs_y__gt=edge_trim_limit, obs_y__lt=num_y_pixels-edge_trim_limit)
    num_iter = 1
    for source in sources:
        sext_dict_list.append(make_sext_dict(source, num_iter))
        num_iter += 1

    return sext_dict_list, fits_filename_path


def get_trim_limit(frame, edge_trim_limit):
    """determine if the image is a square 1-m image and trim
    or if the image is a non-square 0.4-m image and don't trim"""

    num_x_pixels = frame.get_x_size()
    num_y_pixels = frame.get_y_size()
    if abs(num_x_pixels-num_y_pixels) < 10.0:
        edge_trim_limit = edge_trim_limit
    else:
        edge_trim_limit = 0.0
    return edge_trim_limit, num_x_pixels, num_y_pixels


def make_sext_line_list(sext_dict_list):
    """sort the list of dictionary entries and
    create a list of formatted strings to be
    printed in the .sext files needed for mtdlink"""

    sext_line_list = []

    sext_dict_list_sorted = sorted(sext_dict_list, key=lambda k: k['obs_x'])

    for source in sext_dict_list_sorted:
        sext_line = make_sext_file_line(source)
        sext_line_list.append(sext_line)

    return sext_line_list


def make_sext_file(dest_dir, new_catalog, catalog_type):
    """Synthesizes the .sext file needed for running
    mtdlink instead of running sextractor again"""

    sext_dict_list, fits_filename_path = make_sext_dict_list(new_catalog, catalog_type)
    try:
        int(fits_filename_path)
        if fits_filename_path != 0:
            logger.error("Error making SExtractor file for %s" % new_catalog)
            return None
    except ValueError:
        pass
    sext_line_list = make_sext_line_list(sext_dict_list)
    sext_filename = open(os.path.join(dest_dir, os.path.basename(fits_filename_path).replace('.fits', '.sext')), 'w')
    for line in sext_line_list:
        sext_filename.write(line)
        sext_filename.write('\n')
    sext_filename.close()

    return fits_filename_path


def determine_filenames(product):
    """Given a passed <product> filename, determine the corresponding catalog
    filename and vice-versa
    """

    new_product = None
    full_path = product
    product = os.path.basename(product)
    if '_cat.fits' in product:
        new_product = product.replace('_cat', '', 1)
    elif '_ldac.fits' in product:
        new_product = product.replace('_ldac', '', 1)
    else:
        file_bits = product.split(os.extsep)
        if len(file_bits) == 2:
            filename_noext = file_bits[0]
            red_level = filename_noext[-2:]
            if red_level.isdigit():
                if int(red_level) == 90 or int(red_level) == 10:
                    new_product = filename_noext + '_cat' + os.extsep + file_bits[1]
                else:
                    # Uncompressed BANZAI product - output is input
                    new_product = file_bits[0] + os.extsep + file_bits[1]
        elif len(file_bits) == 3:
            # Fpacked BANZAI product - output is input
            new_product = None
            funpack_status = funpack_fits_file(full_path)
            if funpack_status == 0:
                new_product = file_bits[0] + os.extsep + file_bits[1]
    return new_product


def increment_red_level(product):
    """Determines the reduction level of a passed pipeline product <product>,
    and increments the reduction level by 1."""

    new_product = None
    product = os.path.basename(product)
    if '_cat' in product :
        file_bits = product.split('_cat')
        file_bits[1] = '_cat' + file_bits[1]
    elif '_ldac' in product :
        file_bits = product.split('_ldac')
        file_bits[1] = '_ldac' + file_bits[1]
    else:
        file_bits = product.split(os.extsep)
        file_bits[1] = os.extsep + file_bits[1]
    # Fix/fake Swope files
    if 'rccd' in product and '-e7' not in product:
        file_bits[0] = file_bits[0] + '-e71'
    if len(file_bits) == 2:
        filename_noext = file_bits[0]
        red_level = filename_noext[-2:]
        frame_type = filename_noext[-4:-2]
        if red_level.isdigit() and frame_type == '-e':
            red_level = "%02.2d" % (min(int(red_level)+1, 99),)
            filename_noext = filename_noext[:-2] + red_level
            new_product = filename_noext + file_bits[1]
    return new_product


def funpack_fits_file(fpack_file, all_hdus=False):
    """Opens the passed <fpack_file> with fits.open to uncompress it. If
    [all_hdus]=False (default) only the 'SCI' extension is written to the
    uncompressed file. Otherwise all HDUs are written.  A status
    value of 0 is returned if the unpacked file already exists or the uncompress
    was successful, -1 is returned otherwise"""

    file_bits = fpack_file.split(os.extsep)
    if len(file_bits) != 3 and file_bits[-1].lower() != 'fz':
        return -1
    unpacked_file = file_bits[0] + os.extsep + file_bits[1]
    if os.path.exists(unpacked_file):
        return 0
    hdulist = fits.open(fpack_file)

    # Make new primary header and add to new HDUList
    header = hdulist['SCI'].header
    data = hdulist['SCI'].data
    hdu = fits.PrimaryHDU(data, header)
    hdu._bscale = 1.0
    hdu._bzero = 0.0
    hdu.header.remove("BSCALE", ignore_missing=True)
    hdu.header.insert("NAXIS2", ("BSCALE", 1.0), after=True)
    hdu.header.remove("BZERO", ignore_missing=True)
    hdu.header.insert("BSCALE", ("BZERO", 0.0), after=True)
    ccdsum = header.get('CCDSUM', None)
    if ccdsum:
        chunks = ccdsum.split(' ')
        if len(chunks) == 2:
            try:
                xbinning = int(chunks[0])
                hdu.header.insert("CCDSUM", ("XBINNING", xbinning, 'Binning in X direction'), after=True)
                ybinning = int(chunks[0])
                hdu.header.insert("XBINNING", ("YBINNING", ybinning, 'Binning in Y direction'), after=True)
            except ValueError:
                pass
    new_hdulist = fits.HDUList([hdu,])

    if all_hdus:
        # Raw multi-extension frames have all their extensions named SCI; keep them all
        hdu_names = list(set([hdu.name for hdu in hdulist[1:]]))
        raw_mef = False
        if len(hdu_names) == 1 and hdu_names[0].upper() == 'SCI':
            raw_mef = True

        for index, hdu in enumerate(hdulist[1:]):
#            print(index, hdu.name+'X', hdu._summary())
            if hdu.name != 'SCI' or raw_mef is True:
                if hasattr(hdu, 'compressed_data'):
                    new_hdu = fits.ImageHDU(data=hdu.data, header=hdu.header, name=hdu.name)
                else:
                    new_hdu = hdu
                new_hdulist.append(new_hdu)
    new_hdulist.writeto(unpacked_file, checksum=True)
    hdulist.close()
    new_hdulist.close()

    return 0


def extract_sci_image(file_path, catalog_path):
    """Extracts the science image out of the BANZAI multi-extension fits files."""

    fits_file = os.path.basename(file_path)
    fits_filename_path = os.path.join(os.path.dirname(catalog_path), fits_file)

    if os.path.exists(fits_filename_path):
        return fits_filename_path

    try:
        hdulist = fits.open(file_path)
    except OSError as e:
        logger.error(f"Unable to open FITS catalog {fits_filename_path} (Reason={e})")

    try:
        sci_index = hdulist.index_of('SCI')
        hdulist = hdulist[sci_index]
        hdulist.writeto(fits_filename_path)
    except KeyError:
        sci_index = -1

    return fits_filename_path


def search_box(frame, ra, dec, box_halfwidth=3.0, dbg=False):
    """Search CatalogSources for the passed Frame object for sources within a
    box of <box_halfwidth> centered on <ra>, <dec>.
    <ra>, <dec> are in radians, <box_halfwidth> is in arcseconds, default is 3.0"
    """
    box_halfwidth_deg = box_halfwidth / 3600.0
    ra_deg = degrees(ra)
    dec_deg = degrees(dec)
    ra_min = ra_deg - box_halfwidth_deg / cos(dec)
    ra_max = ra_deg + box_halfwidth_deg / cos(dec)
    box_dec_min = dec_deg - box_halfwidth_deg
    box_dec_max = dec_deg + box_halfwidth_deg
    dec_min = min(box_dec_min, box_dec_max)
    dec_max = max(box_dec_min, box_dec_max)
    if dbg:
        logger.debug("Searching %.4f->%.4f, %.4f->%.4f in %s" % (ra_min, ra_max, dec_min, dec_max, frame.filename))

    sources = CatalogSources.objects.filter(frame=frame, obs_ra__range=(ra_min, ra_max), obs_dec__range=(dec_min, dec_max))
    return sources


def get_fits_files(fits_path, match_pattern='*e91.fits'):
    """Look through a directory, uncompressing any fpacked files and return a
    list of all the .fits files"""

    sorted_fits_files = []
    fits_path = os.path.join(fits_path, '')
    if os.path.isdir(fits_path):

        fpacked_files = sorted(glob(fits_path + match_pattern+'.fz'))
        for fpack_file in fpacked_files:
            # For DIA processing
            # funpack_fits_file(fpack_file, all_hdus=True)
            funpack_fits_file(fpack_file)

        sorted_fits_files = sorted(glob(fits_path + match_pattern))

    else:
        logger.error(f"{fits_path} is not a directory")

    return sorted_fits_files


def sanitize_object_name(object_name):
    """Remove problematic characters (space, slash) from object names so it
    can be used for e.g. directory names"""

    clean_object_name = None
    if type(object_name) == str or type(object_name) == np.str_:
        clean_object_name = object_name.strip().replace('(', '').replace(')', '')
        # collapse multiple sequential spaces into a single space.
        clean_object_name = ' '.join(clean_object_name.split())
        # Find the rightmost space and then do space->underscore mapping *left*
        # of that but space->empty string right of that.
        index = clean_object_name.rfind(' ')
        if index > 0:
            first_part = clean_object_name[0:index].replace(' ', '_')
            second_part = clean_object_name[index:].replace(' ', '')
            clean_object_name = first_part + second_part
        clean_object_name = clean_object_name.replace('/P', 'P').replace('/', '_')
        # Additional mangling for calibration stars (StaticSources)
        clean_object_name = clean_object_name.replace('+', '').replace('-', '_')

    return clean_object_name


def make_object_directory(filepath, object_name_or_block, block_id_or_block):

    if isinstance(object_name_or_block, Block):
        filepath = os.path.join(filepath, object_name_or_block.get_blockdayobs, '')
        object_name = object_name_or_block.current_name()
    else:
        object_name = object_name_or_block
    object_directory = sanitize_object_name(object_name)
    if isinstance(block_id_or_block, Block):
        block_id = block_id_or_block.get_blockuid[0]
    else:
        block_id = block_id_or_block
    if block_id != '':
        object_directory = object_directory + '_' + str(block_id)
    object_directory = os.path.join(os.path.dirname(filepath), object_directory, '')
    if not os.path.exists(object_directory):
        oldumask = os.umask(0o002)
        os.makedirs(object_directory)
        os.umask(oldumask)
    return object_directory


def make_object_directory_from_block(dataroot, block, time_now=None):
    """Construct a path to data from the <dataroot> (normally settings.DATA_ROOT)
    and the Block <block>. The name of the object is retrieved from the
    Block (using `block.current_name()`) and this is joined to the BLOCKUID(s)
    and the directory(ies) paths are created (if they don't already exist).
    The created directory paths are returned in a list. In the case of a single
    directory this is flattened down to a string. In the case of an unobserved
    Block with no related Frames (or a failure in the archive call in
    `Block.get_blockdayobs` - hopefully rare), None is returned.
    If the Block is older than 2 years, the year is added to the path to avoid
    too many directories in a single directory. This is determined by comparing
    the Block end time to the current time (or a passed `time_now` value for testing).
    """

    object_name = sanitize_object_name(block.current_name())
    object_directory_root = os.path.dirname(dataroot)
    old_data_cutoff = 2 * 365 # 2 years
    if time_now is None:
        time_now = datetime.now(UTC).replace(tzinfo=None)

    dayobs = block.get_blockdayobs
    if dayobs is None:
        logger.warning("No DAYOBS found - unobserved Block?")
        return None
    if block.block_end < time_now - timedelta(days=old_data_cutoff):
        year = block.block_end.year
        if str(year) + os.sep not in object_directory_root:
            object_directory_root = os.path.join(object_directory_root, str(year), '')
    if dayobs not in object_directory_root:
        object_directory_root = os.path.join(object_directory_root, dayobs)
    object_directories = []
    for block_id in block.get_blockuid:
        object_directory = os.path.join(object_directory_root, object_name + '_' + str(block_id), '')
        if not os.path.exists(object_directory):
            oldumask = os.umask(0o002)
            os.makedirs(object_directory)
            os.umask(oldumask)
        object_directories.append(object_directory)

    # If only a single item, flatten back down
    if len(object_directories) == 1:
        object_directories = object_directories[0]
    return object_directories


def sort_rocks(fits_files):
    """Takes a list of FITS files and creates directories for each asteroid
    object and unique block number (i.e. if an object is observed more than
    once, it will get a separate directory). The input fits files are then
    symlinked into the appropriate directory.
    A list of the directory names is return, with the entries being of the form
    <object name>_<block id #>"""

    objects = []
    for fits_filepath in fits_files:
        fits_header, fits_table, cattype = open_fits_catalog(fits_filepath, header_only=True)
        object_name = fits_header.get('OBJECT', None)
        block_id = fits_header.get('BLKUID', '').replace('/', '')
        if object_name:
            object_directory = make_object_directory(fits_filepath, object_name, block_id)
            if os.path.basename(object_directory) not in objects:
                objects.append(os.path.basename(object_directory))
            dest_filepath = os.path.join(object_directory, os.path.basename(fits_filepath))
            # if the file is an e91 and an e11 exists in the working directory, remove the link to the e11 and link the e91
            if 'e91' in fits_filepath:
                if os.path.lexists(dest_filepath.replace('e91.fits', 'e11.fits')):
                    os.unlink(dest_filepath.replace('e91.fits', 'e11.fits'))
                if not os.path.lexists(dest_filepath):
                    os.symlink(fits_filepath, dest_filepath)
            # if the file is an e11 and an e91 doesn't exit in the working directory, create link to the e11
            elif 'e11' in fits_filepath and not os.path.exists(dest_filepath.replace('e11.fits', 'e91.fits')):
                if not os.path.exists(dest_filepath):
                    os.symlink(fits_filepath, dest_filepath)
            # if the file is an e00 and an e91 doesn't exist in the working directory, create link to the e00
            elif 'e00' in fits_filepath and not os.path.exists(dest_filepath.replace('e00.fits', 'e91.fits')):
                if not os.path.exists(dest_filepath):
                    os.symlink(fits_filepath, dest_filepath)
    return objects


def find_first_last_frames(fits_files):
    """Determines the first and last reduced frames in the DB for a list of
    passed <fits_files> (which may have paths).
    The Frame objects for the earliest and latest frames are returned if all
    are found, otherwise None is returned.
    """

    first_frame = Frame(midpoint=datetime.max)
    last_frame = Frame(midpoint=datetime.min)
    for fits_filepath in fits_files:
        fits_file = os.path.basename(fits_filepath)
        try:
            frame = Frame.objects.get(filename=fits_file, frametype__in=(Frame.BANZAI_QL_FRAMETYPE, Frame.BANZAI_RED_FRAMETYPE))
        except Frame.DoesNotExist:
            logger.error("Cannot find Frame DB entry for %s" % fits_file)
            first_frame = last_frame = None
            break
        except Frame.MultipleObjectsReturned:
            logger.error("Found multiple entries in DB for %s" % fits_file)
            first_frame = last_frame = None
            break
        if frame.midpoint < first_frame.midpoint:
            first_frame = frame
        if frame.midpoint > last_frame.midpoint:
            last_frame = frame
    return first_frame, last_frame


def create_initial_MRO_wcs(fits_file):
    """
    Create an initial MRO WCS in <fits_file> if not present
    """

    status = 0
    try:
        hdulist = fits.open(fits_file, mode='update')
    except OSError as e:
        logger.error("Unable to open FITS catalog %s (Reason=%s)" % (fits_file, e))
        return -1

    # Verify HDUs first
    try:
        for hdu in hdulist:
            hdu.verify('exception')
    except OSError:
        logger.error("Verification of FITS catalog {} failed".format(fits_file))
        return -2

    fits_header = hdulist[0].header
    w = WCS(fits_header)
    if w.is_celestial is False:
        new_wcs = WCS(naxis=2)
        new_wcs._naxis = (fits_header['NAXIS1'], fits_header['NAXIS2'])
        new_wcs.wcs.crpix = [fits_header['NAXIS1']/2.0, fits_header['NAXIS2']/2.0]
        pixscale = 0.1323658386327315
        x_pixscale = pixscale * fits_header['XBINNING']
        y_pixscale = pixscale * fits_header['YBINNING']
        # Assume North up East left
        new_wcs.wcs.cdelt = np.array([-x_pixscale/3600.0, y_pixscale/3600.0])
        tel_pos = coord.SkyCoord(fits_header['RA'], fits_header['DEC'], unit=(u.hourangle, u.deg))
        new_wcs.wcs.crval = [tel_pos.ra.deg, tel_pos.dec.deg]
        new_wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
        fits_header.update(new_wcs.to_header())
        hdulist.writeto(fits_file, checksum=True, overwrite=True)
    del w
    hdulist.close()
    return status

def robomean(data, sigma=3, eps=0.5, idl_math=True):
    """
    Calculates the mean, standard deviation, skewness, and kurtosis of a dataset.

    Args:
    data: A list or NumPy array of numerical data.
    sigma: The number of standard deviations from the mean to clip (<thresh> in original IDL)
    eps: Smallest significant change in mean in units of the standard deviation.

    Returns:
    A dictionary containing the calculated statistics.
    """

    if isinstance(data, np.ndarray) is False:
        data = np.array(data)
    num_finite = np.sum(np.isfinite(data))
    good = np.isfinite(data)

    if num_finite == 0:
        mean_val = std_dev_val = skew_val = kurt_val = 0.0
        nfinal = 0
    elif num_finite == 1:
        mean_val = data[good][0]
        std_dev_val = skew_val = kurt_val = 0.0
        nfinal = 1
    else:
        mean_val = np.mean(data[good], dtype=np.float64)
        std_dev_val = np.std(data[good], ddof=1,  dtype=np.float64)
        if idl_math:
            skew_val = (1.0/len(data[good]))* np.sum(((data[good]-mean_val)/std_dev_val)**3)
            kurt_val = (1.0/len(data[good]))* np.sum(((data[good]-mean_val)/std_dev_val)**4)-3.0
        else:
            skew_val = skew(data[good])
            kurt_val = kurtosis(data[good])
        nfinal = len(data[good])

    # Number that pass clip threshold
    new_good = (np.abs( data[good] - mean_val ) / std_dev_val <= sigma)
    num_good = np.sum(new_good)
    if num_good > 0:
        mean_val, median, std_dev_val = sigma_clipped_stats(data[good], std_ddof=1)
        good = good & new_good
        skew_val = (1.0/len(data[good]))* np.sum(((data[good]-mean_val)/std_dev_val)**3)
        kurt_val = (1.0/len(data[good]))* np.sum(((data[good]-mean_val)/std_dev_val)**4)-3.0
        nfinal = num_good

    return {
      "mean": mean_val,
      "stddev": std_dev_val,
      "skewness": skew_val,
      "kurtosis": kurt_val,
      "nfinal" : nfinal
    }

def skysclim(image, npts=601, lowclip=0.0, hiclip=1.0, sigma=3.0):
    """
    Calculates the low and high values in data numbers (DN) of a image to provide a good stretch.

    Args:
    npts - Maximum number of points to grab at random from image for scaling
           information.  Default=601.
    lowclip - fraction of random sample to clip at the low end of the signal.
              If lowclip=.1 and npts=100, then the 10 lowest values in the
              random sample are excluded BEFORE the robust mean is computed
              for the stretch range.  This option will probably be just a bit
              slower if invoked.  This option will likely be more robust against
              extreme values in the image.  Default=0.0 (no clipping)
    hiclip  - fraction of random sample to clip at the high end of the signal.
              If hiclip=.9 and npts=100, then the 10 highest values in the
              random sample are excluded BEFORE the robust mean is computed
              for the stretch range.  This option will probably be just a bit
              slower if invoked.  This option will likely be more robust against
              extreme values in the image.  Default=1.0 (no clipping)
    sigma: The number of standard deviations from the mean to clip (<thresh> in original IDL)

    Returns:
    A dictionary containing the calculated statistics.
      lowval - Low DN value for sky stretch  (meanval-3.0*sigma)
      hival  - High DN value for sky stretch (meanval+5.0*sigma)
      meanval - Mean of random sample
      sigma   - standard deviation of random sample
    """

    stats = {'lowval' : 0.0, 'hival' : 0.0, 'meanval' : 0.0, 'stddev' : 0.0}

    # Check the image is at least as big as npts
    cnpts = min(npts, image.size)

    # generate random indicies to get a random sample of the image
    idx = random.sample(range(0, image.size-1), cnpts)

    # extract portion
    sample = image.flatten(order='C')[idx]

    if lowclip > 0.0 or hiclip < 1.0:
        pass
    #   ; sort
    #   s = sort( sample )

    #   ; get index bounds of clipped region
    #   t1 = long(lowclip * cnpts) > 0L
    #   t2 = long(hiclip * cnpts) < long(cnpts-1)

    #   tmpbad = bad[s[t1:t2]]
    #   bad[*] = 1B
    #   robomean,sample[s[t1:t2]],thresh,0.5,meanval,dummy,sigma, $
    #      bad=tmpbad,stdmean=stdmean
    #   bad[s[t1:t2]] = tmpbad
    else:

        results = robomean(sample, sigma, 0.5)
        stats['meanval'] = results['mean']
        stats['stddev'] = results['stddev']


    stats['lowval'] = stats['meanval'] - 3.0*stats['stddev']
    stats['hival'] = stats['meanval'] + 5.0*stats['stddev']

    return stats

def trim_catalog(catalog, data=None, max_dist=30, max_saturate=70000):
    good=[]
    x_column = 'XWIN_IMAGE'
    y_column = 'YWIN_IMAGE'
    flags_column = 'FLAGS'
    flux_column = 'FLUX_MAX'
    if x_column not in catalog.colnames and y_column not in catalog.colnames:
        # NEOx renamed columns
        x_column = 'ccd_x'
        y_column = 'ccd_y'
        flags_column = 'flags'
        flux_column = 'flux_max'
    for i in range(len(catalog[x_column])):
        try:
            a = int(catalog[x_column][i])
            b = int(catalog[y_column][i])
            if data:
                m = np.max(data[b-4:b+5,a-4:a+5])
            else:
                m = catalog[flux_column][i]
        except:
            pass
        dist = np.sort(((catalog[x_column]-catalog[x_column][i])**2+(catalog[y_column]-catalog[y_column][i])**2)**0.5)
        d = dist[1]
        if catalog[flags_column][i]==0 and d > max_dist and m < max_saturate:
            good.append(True)
        else:
            good.append(False)
    good = np.array(good)
    outcatalog = catalog[good]
    return outcatalog
