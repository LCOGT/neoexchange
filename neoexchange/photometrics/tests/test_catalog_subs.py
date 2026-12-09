"""
NEO exchange: NEO observing portal for Las Cumbres Observatory
Copyright (C) 2016-2019 LCO

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
"""

from datetime import datetime, timedelta
from unittest import skipIf, skip
from math import sqrt, log10, log, cos, radians
import os
from glob import glob
import tempfile
import random
import shutil
import stat

from mock import patch, MagicMock
from django.test import TestCase, SimpleTestCase, tag
from django.forms.models import model_to_dict
from astropy.io import fits
from astropy.wcs import WCS
from astropy.tests.helper import assert_quantity_allclose
from astropy.wcs.utils import proj_plane_pixel_scales
from astropy.table import Table, QTable, MaskedColumn
from astropy.time import Time
from astropy.coordinates import Angle
import astropy.units as u
from numpy import where, array
from numpy.testing import assert_allclose
from dateutil.parser import parse

from core.models import Body, Proposal, Block, Frame, SuperBlock, CatalogSources
from neox.tests.mocks import mock_get_vizier_catalog_table

# Import module to test
from photometrics.catalog_subs import *
from core.views import check_catalog_and_refit

# Disable logging during testing
import logging
logger = logging.getLogger(__name__)
# Disable anything below CRITICAL level
logging.disable(logging.CRITICAL)


class ZeropointUnitTest(TestCase):

    def setUp(self):
        # Maybe do some static test catalog reading later
        # test if no catalog input, use default catalog
        # test_data = __file__.replace('.py', '_UCAC4.dat') #test_data_file captured with cat_table.write('test_ca
        # test_data = '/home/sgreenstreet/git/neoexchange/neoexchange/photometrics/tests/test_catalog_subs_UCAC4.d
        # mock_vizier().query_region().__getitem__.return_value=Table.read(test_data, format='csv')
        pass

    def compare_tables(self, expected_table, table, column, num_to_check=6, precision=6):

        for i in range(0, num_to_check+1):
            self.assertAlmostEqual(expected_table[column][i], table[column][i], precision)

    # @patch('photometrics.catalog_subs.Vizier')
    # def test_get_cat_ra_dec(self, mock_vizier):
    @tag('network')
    def test_get_cat_ra_dec(self):
        # test getting a single ra, dec, and rmag out of the default UCAC4 catalog
        # test_data = __file__.replace('.py', '_UCAC4.dat') #test_data_file captured with cat_table.write('test_catalog_subs_UCAC4.dat', format='csv')
        # test_data = '/home/sgreenstreet/git/neoexchange/neoexchange/photometrics/tests/test_catalog_subs_UCAC4.dat'
        # test_query_result = []
        # test_query_result.append(Table.read(test_data, format='csv'))
        # mock_vizier().query_region().__getitem__.return_value=test_query_result
        # print mock_vizier().query_region().__getitem__.return_value#['_RAJ2000'][0]
        # print len(mock_vizier().query_region().__getitem__.return_value)
        # print mock_vizier().query_region().__getitem__(0)
        # print test_query_result.__getitem__(0)
        # print test_query_result[0]
        # print len(test_query_result)
        # mock_vizier().query_region().__getitem__.return_value=Table.read(test_data, format='csv')
        # print mock_vizier().query_region().__getitem__.return_value[0]#['_RAJ2000'][0]
        # print len(mock_vizier().query_region().__getitem__.return_value[0])

        expected_ra_first_source = 299.29474599999998

        expected_dec_first_source = 34.973799999999997

        expected_rmag_third_source = 12.642

        expected_len_cat_table = 1607

        cat_table, cat_name = get_vizier_catalog_table(299.590, 35.201, "30m", "30m", "UCAC4")
        # print(cat_table['_RAJ2000'][0], cat_table['_DEJ2000'][0]#, cat_table['rmag'][2])
        # print(cat_name)
        # print(cat_table)

        ra_first_source = cat_table['RAJ2000'][0]

        dec_first_source = cat_table['DEJ2000'][0]

        rmag_third_source = cat_table['rmag'][2]

        self.assertAlmostEqual(expected_ra_first_source, ra_first_source, 6)
        self.assertAlmostEqual(expected_dec_first_source, dec_first_source, 6)
        self.assertAlmostEqual(expected_rmag_third_source, rmag_third_source, 2)
        self.assertEqual(expected_len_cat_table, len(cat_table))

    # @patch('photometrics.catalog_subs.Vizier')
    # def test_no_cat(self, mock_vizier):
    @tag('network')
    def test_no_cat(self):

        expected_ra_first_source = 299.29474599999998

        expected_dec_first_source = 34.973799999999997

        expected_rmag_third_source = 12.642

        expected_len_cat_table = 1607

        cat_table, cat_name = get_vizier_catalog_table(299.590, 35.201, "30m", "30m")

        ra_first_source = cat_table['RAJ2000'][0]

        dec_first_source = cat_table['DEJ2000'][0]

        rmag_third_source = cat_table['rmag'][2]

        self.assertAlmostEqual(expected_ra_first_source, ra_first_source, 6)
        self.assertAlmostEqual(expected_dec_first_source, dec_first_source, 6)
        self.assertAlmostEqual(expected_rmag_third_source, rmag_third_source, 2)
        self.assertEqual(expected_len_cat_table, len(cat_table))

#    @patch('photometrics.catalog_subs.Vizier')
#    def test_get_cat_ra_dec_not_default(self, mock_vizier):
    @tag('network')
    def test_get_cat_ra_dec_not_default(self):

        expected_ra_first_source = 299.29136599999998

        expected_dec_first_source = 35.242404000000001

        expected_rmag_first_source = 14.32

        expected_len_cat_table = 737

        cat_table, cat_name = get_vizier_catalog_table(299.590, 35.201, "30m", "30m", "PPMXL")

        ra_first_source = cat_table['RAJ2000'][0]

        dec_first_source = cat_table['DEJ2000'][0]

        rmag_first_source = cat_table['r2mag'][0]

        self.assertAlmostEqual(expected_ra_first_source, ra_first_source, 8)
        self.assertAlmostEqual(expected_dec_first_source, dec_first_source, 8)
        self.assertAlmostEqual(expected_rmag_first_source, rmag_first_source, 3)
        self.assertEqual(expected_len_cat_table, len(cat_table))

#    @patch('photometrics.catalog_subs.Vizier')
#    def test_get_cat_diff_rmag_limit(self, mock_vizier):
    @tag('network')
    def test_get_cat_diff_rmag_limit(self):

        expected_ra_last_source = 299.82885099999999

        expected_dec_last_source = 34.998407

        expected_rmag_last_source = 14.5

        expected_len_cat_table = 443

        cat_table, cat_name = get_vizier_catalog_table(299.590, 35.201, "30m", "30m", rmag_limit="<=14.5", cat_name="PPMXL")

        ra_last_source = cat_table['RAJ2000'][-1]

        dec_last_source = cat_table['DEJ2000'][-1]

        rmag_last_source = cat_table['r2mag'][-1]

        self.assertAlmostEqual(expected_ra_last_source, ra_last_source, 8)
        self.assertAlmostEqual(expected_dec_last_source, dec_last_source, 6)
        self.assertAlmostEqual(expected_rmag_last_source, rmag_last_source, 1)
        self.assertEqual(expected_len_cat_table, len(cat_table))

#    @patch('photometrics.catalog_subs.Vizier')
#    def test_get_cat_diff_row_limit(self, mock_vizier):
    @tag('network')
    def test_get_cat_diff_row_limit(self):

        expected_ra_first_source = 299.29136599999998

        expected_dec_first_source = 35.242404000000001

        expected_rmag_first_source = 14.32

        expected_len_cat_table = 737

        cat_table, cat_name = get_vizier_catalog_table(299.590, 35.201, "30m", "30m", set_row_limit=40, cat_name="PPMXL")

        ra_first_source = cat_table['RAJ2000'][0]

        dec_first_source = cat_table['DEJ2000'][0]

        rmag_first_source = cat_table['r2mag'][0]

        self.assertAlmostEqual(expected_ra_first_source, ra_first_source, 8)
        self.assertAlmostEqual(expected_dec_first_source, dec_first_source, 8)
        self.assertAlmostEqual(expected_rmag_first_source, rmag_first_source, 2)
        self.assertEqual(expected_len_cat_table, len(cat_table))

#    @patch('photometrics.catalog_subs.Vizier')
#    def test_get_cat_diff_width(self, mock_vizier):
    @tag('network')
    def test_get_cat_diff_width(self):

        expected_ra_last_source = 299.74110200000001

        expected_dec_last_source = 35.313324999999999

        expected_rmag_3rdlast_source = 14.81

        expected_len_cat_table = 408

        cat_table, cat_name = get_vizier_catalog_table(299.590, 35.201, "15m", "15m")

        ra_last_source = cat_table['RAJ2000'][-1]

        dec_last_source = cat_table['DEJ2000'][-1]

        rmag_3rdlast_source = cat_table['rmag'][-3]

        self.assertAlmostEqual(expected_ra_last_source, ra_last_source, 6)
        self.assertAlmostEqual(expected_dec_last_source, dec_last_source, 6)
        self.assertAlmostEqual(expected_rmag_3rdlast_source, rmag_3rdlast_source, 2)
        self.assertEqual(expected_len_cat_table, len(cat_table))

#    @patch('photometrics.catalog_subs.Vizier')
#    def test_get_cat_ra_dec_above_row_limit(self, mock_vizier):
    @tag('network')
    def test_get_cat_ra_dec_above_row_limit(self):

        expected_ra_last_source = 267.35990700000002

        expected_dec_last_source = -28.212005999999999

        expected_rmag_last_source = 14.54

        expected_len_cat_table = 11838

        cat_table, cat_name = get_vizier_catalog_table(266.4168, -29.0078, "100m", "100m", "PPMXL")

        ra_last_source = cat_table['RAJ2000'][-1]

        dec_last_source = cat_table['DEJ2000'][-1]

        rmag_last_source = cat_table['r2mag'][-1]

        self.assertAlmostEqual(expected_ra_last_source, ra_last_source, 8)
        self.assertAlmostEqual(expected_dec_last_source, dec_last_source, 8)
        self.assertAlmostEqual(expected_rmag_last_source, rmag_last_source, 2)
        self.assertEqual(expected_len_cat_table, len(cat_table))

#    @patch('photometrics.catalog_subs.Vizier')
#    def test_get_cat_ra_dec_empty_list_PPMXL(self, mock_vizier):
    @skip("Defunct catalog / needs mock")
    def test_get_cat_ra_dec_empty_list_PPMXL(self):

        expected_ra_last_source = 0.0

        expected_dec_last_source = 0.0

        expected_rmag_last_source = 0.0

        expected_len_cat_table = 100000

        cat_table, cat_name = get_vizier_catalog_table(298.590, 35.201, "0.5m", "0.5m", "PPMXL")

        ra_last_source = cat_table['RAJ2000'][-1]

        dec_last_source = cat_table['DEJ2000'][-1]

        rmag_last_source = cat_table['rmag'][-1]  # will replace cat_name with UCAC4 after failing with PPMXL

        self.assertAlmostEqual(expected_ra_last_source, ra_last_source, 8)
        self.assertAlmostEqual(expected_dec_last_source, dec_last_source, 8)
        self.assertAlmostEqual(expected_rmag_last_source, rmag_last_source, 2)
        self.assertEqual(expected_len_cat_table, len(cat_table))

#    @patch('photometrics.catalog_subs.Vizier')
#    def test_get_cat_ra_dec_empty_list_UCAC4(self, mock_vizier):
    @skip("Defunct catalog / needs mock")
    def test_get_cat_ra_dec_empty_list_UCAC4(self):

        expected_ra_last_source = 0.0

        expected_dec_last_source = 0.0

        expected_rmag_last_source = 0.0

        expected_len_cat_table = 100000

        cat_table, cat_name = get_vizier_catalog_table(298.590, 35.201, "0.5m", "0.5m")

        ra_last_source = cat_table['RAJ2000'][-1]

        dec_last_source = cat_table['DEJ2000'][-1]

        rmag_last_source = cat_table['r2mag'][-1]  # will replace cat_name with PPMXL after failing with UCAC4

        self.assertAlmostEqual(expected_ra_last_source, ra_last_source, 8)
        self.assertAlmostEqual(expected_dec_last_source, dec_last_source, 8)
        self.assertAlmostEqual(expected_rmag_last_source, rmag_last_source, 2)
        self.assertEqual(expected_len_cat_table, len(cat_table))

    @tag('network')
    def test_get_cat_ra_dec_empty_rmag_column_UCAC4(self):

        expected_ra_last_source = 306.66333600

        expected_dec_last_source = -26.750156

        expected_rmag_last_source = 14.7

        expected_len_cat_table = 52

        cat_table, cat_name = get_vizier_catalog_table(306.6792, -26.6278, "15m", "15m")

        ra_last_source = cat_table['RAJ2000'][-1]

        dec_last_source = cat_table['DEJ2000'][-1]

        rmag_last_source = cat_table['r2mag'][-1]  # will replace cat_name with PPMXL after failing with UCAC4

        self.assertAlmostEqual(expected_ra_last_source, ra_last_source, 8)
        self.assertAlmostEqual(expected_dec_last_source, dec_last_source, 8)
        self.assertAlmostEqual(expected_rmag_last_source, rmag_last_source, 2)
        self.assertEqual(expected_len_cat_table, len(cat_table))

    @tag('network')
    def test_get_cat_ra_dec_GAIA_DR2(self):

        expected_ra_first_source = 299.84644068600
        expected_dec_first_source = 34.96403374990
        expected_rmag_first_source = 14.7231
        expected_e_rmag_first_source = 0.0003
        expected_flags_first_source = 0
        expected_len_cat_table = 574

        cat_table, cat_name = get_vizier_catalog_table(299.590, 35.201, "30m", "30m", "GAIA-DR2")

        ra_first_source = cat_table['RAJ2000'][0]
        dec_first_source = cat_table['DEJ2000'][0]
        rmag_first_source = cat_table['Gmag'][0]
        e_rmag_first_source = cat_table['e_Gmag'][0]
        flags_first_source = cat_table['Dup'][0]

        self.assertAlmostEqual(expected_ra_first_source, ra_first_source, 8)
        self.assertAlmostEqual(expected_dec_first_source, dec_first_source, 8)
        self.assertAlmostEqual(expected_rmag_first_source, rmag_first_source, 5)
        self.assertAlmostEqual(expected_e_rmag_first_source, e_rmag_first_source, 5)
        self.assertEqual(expected_flags_first_source, flags_first_source)
        self.assertEqual(expected_len_cat_table, len(cat_table))

    @tag('network')
    def test_get_cat_ra_dec_GAIA_DR3(self):

        expected_ra_first_source = 299.84644076951
        expected_dec_first_source = 34.96403366138
        expected_rmag_first_source = 14.710151
        expected_e_rmag_first_source = 0.002764
        expected_flags_first_source = 0
        expected_len_cat_table = 581

        cat_table, cat_name = get_vizier_catalog_table(299.590, 35.201, "30m", "30m", "GAIA-DR3")

        ra_first_source = cat_table['RAJ2000'][0]
        dec_first_source = cat_table['DEJ2000'][0]
        rmag_first_source = cat_table['Gmag'][0]
        e_rmag_first_source = cat_table['e_Gmag'][0]
        flags_first_source = cat_table['Dup'][0]

        self.assertAlmostEqual(expected_ra_first_source, ra_first_source, 8)
        self.assertAlmostEqual(expected_dec_first_source, dec_first_source, 8)
        self.assertAlmostEqual(expected_rmag_first_source, rmag_first_source, 5)
        self.assertAlmostEqual(expected_e_rmag_first_source, e_rmag_first_source, 5)
        self.assertEqual(expected_flags_first_source, flags_first_source)
        self.assertEqual(expected_len_cat_table, len(cat_table))

    def test_cross_match_UCAC4_longerThan_testFITS(self):
        # test with cat 1 as longer UCAC4 table values and cat 2 as shorter test FITS table values

        expected_cross_match_table_data = [(299.303973, 299.304084, 1.11e-04, 35.20152, 35.201634, 1.1400e-04, 0.0, 13.8500003815, 0.05, 13.8500003815),
                                           (299.828851, 299.828851, 0.0, 34.99841, 34.998407, 3.0000e-06, 0.0, 14.5, 0.01, 14.5),
                                           (299.291455, 299.291366, 8.9000e-5, 35.242368, 35.242404, 3.6000e-05, 0.0, 14.3199996948, 0.03, 14.3199996948),
                                           (299.510127, 299.510143, 1.6000e-05, 34.960327, 34.960303, 2.4000e-05, 15.5469999313, 14.4499998093, 0.05, 1.097000),
                                           (299.308515, 299.308579, 6.4000e-05, 35.165529, 35.165495, 3.4000e-05, 15.0059995651, 14.8900003433, 0.02, 0.115999),
                                           (299.709162, 299.709139, 2.3000e-05, 35.218112, 35.218109, 3.0000e-06, 13.3520002365, 12.7700004578, 0.0, 0.582000),
                                           (299.860889, 299.860871, 1.8000e-05, 35.381485, 35.381474, 1.1000e-05, 14.9130001068, 14.0799999237, 0.0, 0.833000)]

        expected_cross_match_table = Table(rows=expected_cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff',
                                                                                        'Dec Cat 1', 'Dec Cat 2', 'Dec diff',
                                                                                        'r mag Cat 1', 'r mag Cat 2', 'r mag err',
                                                                                        'r mag diff'), dtype=('f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))

        table_cat_1_data = [(299.303973, 35.20152, 0.0, 0),
                            (299.828851, 34.99841, 0.0, 0),
                            (299.291455, 35.242368, 0.0, 0),
                            (299.510127, 34.960327, 15.5469999313, 0),
                            (299.308515, 35.165529, 15.0059995651, 0),
                            (299.709162, 35.218112, 13.3520002365, 0),
                            (299.860889, 35.381485, 14.9130001068, 0)]

        table_cat_1 = Table(rows=table_cat_1_data, names=('obs_ra', 'obs_dec', 'obs_mag', 'flags'), dtype=('f8', 'f8', 'f8', 'i2'))

        table_cat_2_data = [(299.291366, 35.242404, 14.3199996948, 3, 0),
                            (299.304084, 35.201634, 13.8500003815, 5, 0),
                            (299.480004, 34.965488, 14.3800001144, 3, 0),
                            (299.308579, 35.165495, 14.8900003433, 2, 0),
                            (299.828851, 34.998407, 14.5, 1, 0),
                            (299.510143, 34.960303, 14.4499998093, 5, 0),
                            (299.709139, 35.218109, 12.7700004578, 0, 0),
                            (299.860871, 35.381474, 14.0799999237, 0, 0)]

        table_cat_2 = Table(rows=table_cat_2_data, names=('RAJ2000', 'DEJ2000', 'rmag', 'e_rmag', 'flags'), dtype=('f8', 'f8', 'f8', 'f8', 'i2'))

        cross_match_table = cross_match(table_cat_1, table_cat_2)

        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 1')
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 2')
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA diff', precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 1')
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 2')
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec diff', precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 1', precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 2', precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag err', precision=2)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag diff')

    def test_cross_match_UCAC4_shorterThan_testFITS(self):
        # test with cat 1 as longer test FITS table values and cat 2 as shorter UCAC4 table values to test cat reordering
        # also tests filtering of poor cross matches

        expected_cross_match_table_data = [(299.291366, 299.291455, 8.9000e-5, 35.242404, 35.242368, 3.6000e-05, 14.3199996948, 0.0, 0.03, 14.3199996948),
                                           (299.304084, 299.303973, 1.11e-04, 35.201634, 35.20152, 1.1400e-04, 13.8500003815, 0.0, 0.05, 13.8500003815),
                                           (299.480004, 299.479984, 2.0000e-05, 34.965488, 34.965502, 1.4000e-05, 14.3800001144, 0.0, 0.03, 14.3800001144),
                                           (299.308579, 299.308515, 6.4000e-05, 35.165495, 35.165529, 3.4000e-05, 14.8900003433, 15.0059995651, 0.02, 0.115999),
                                           (299.828851, 299.828851, 0.0, 34.998407, 34.99841, 3.0000e-06, 14.5, 0.0, 0.01, 14.5),
                                           (299.510143, 299.510127, 1.6000e-05, 34.960303, 34.960327, 2.4000e-05, 14.4499998093, 15.5469999313, 0.05, 1.097000),
                                           (299.709139, 299.709162, 2.3000e-05, 35.218109, 35.218112, 3.0000e-06, 12.7700004578, 13.3520002365, 0.0, 0.582000),
                                           (299.860871, 299.860889, 1.8000e-05, 35.381474, 35.381485, 1.1000e-05, 14.0799999237, 14.9130001068, 0.0, 0.833000)]

        expected_cross_match_table = Table(rows=expected_cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff', 'Dec Cat 1',
                                                                                        'Dec Cat 2', 'Dec diff', 'r mag Cat 1', 'r mag Cat 2',
                                                                                        'r mag err', 'r mag diff'), dtype=('f8', 'f8', 'f8', 'f8',
                                                                                                                           'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))

        table_cat_1_data = [(299.303973, 35.20152, 0.0, 0),
                            (299.828851, 34.99841, 0.0, 0),
                            (299.291455, 35.242368, 0.0, 0),
                            (299.479984, 34.965502, 0.0, 0),
                            (299.510127, 34.960327, 15.5469999313, 0),
                            (299.308515, 35.165529, 15.0059995651, 0),
                            (299.884478, 34.978454, 0.0, 0),
                            (299.709162, 35.218112, 13.3520002365, 0),
                            (299.860889, 35.381485, 14.9130001068, 0)]

        table_cat_1 = Table(rows=table_cat_1_data, names=('obs_ra', 'obs_dec', 'obs_mag', 'flags'), dtype=('f8', 'f8', 'f8', 'i2'))

        table_cat_2_data = [(299.291366, 35.242404, 14.3199996948, 3, 0),
                            (299.304084, 35.201634, 13.8500003815, 5, 0),
                            (299.480004, 34.965488, 14.3800001144, 3, 0),
                            (299.308579, 35.165495, 14.8900003433, 2, 0),
                            (299.828851, 34.998407, 14.5, 1, 0),
                            (299.510143, 34.960303, 14.4499998093, 5, 0),
                            (299.709139, 35.218109, 12.7700004578, 0, 0),
                            (299.860871, 35.381474, 14.0799999237, 0, 0)]

        table_cat_2 = Table(rows=table_cat_2_data, names=('RAJ2000', 'DEJ2000', 'rmag', 'e_rmag', 'flags'), dtype=('f8', 'f8', 'f8', 'f8', 'i2'))

        cross_match_table = cross_match(table_cat_1, table_cat_2)

        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 1', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 2', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA diff', num_to_check=7, precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 1', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 2', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec diff', num_to_check=7, precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 1', num_to_check=7, precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 2', num_to_check=7, precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag err', num_to_check=7, precision=2)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag diff', 7)

    def test_cross_match_PPMXL_shorterThan_testFITS(self):
        # test with cat 1 as longer test FITS table values and cat 2 as shorter PPMXL table values to test cat reordering
        # also tests filtering of poor cross matches

        expected_cross_match_table_data = [(299.291366, 299.291455, 8.9000e-5, 35.242404, 35.242368, 3.6000e-05, 14.3199996948, 0.0, 0.0, 14.3199996948),
                                           (299.304084, 299.303973, 1.11e-04, 35.201634, 35.20152, 1.1400e-04, 13.8500003815, 0.0, 0.0, 13.8500003815),
                                           (299.480004, 299.479984, 2.0000e-05, 34.965488, 34.965502, 1.4000e-05, 14.3800001144, 0.0, 0.0, 14.3800001144),
                                           (299.308579, 299.308515, 6.4000e-05, 35.165495, 35.165529, 3.4000e-05, 14.8900003433, 15.0059995651, 0.0, 0.115999),
                                           (299.828851, 299.828851, 0.0, 34.998407, 34.99841, 3.0000e-06, 14.5, 0.0,  0.0, 14.5),
                                           (299.510143, 299.510127, 1.6000e-05, 34.960303, 34.960327, 2.4000e-05, 14.4499998093, 15.5469999313, 0.0, 1.097000),
                                           (299.709139, 299.709162, 2.3000e-05, 35.218109, 35.218112, 3.0000e-06, 12.7700004578, 13.3520002365, 0.0, 0.582000),
                                           (299.860871, 299.860889, 1.8000e-05, 35.381474, 35.381485, 1.1000e-05, 14.0799999237, 14.9130001068, 0.0, 0.833000)]

        expected_cross_match_table = Table(rows=expected_cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff', 'Dec Cat 1',
                                                                                        'Dec Cat 2', 'Dec diff', 'r mag Cat 1', 'r mag Cat 2',
                                                                                        'r mag err', 'r mag diff'), dtype=('f8', 'f8', 'f8',
                                                                                                                           'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))

        table_cat_1_data = [(299.303973, 35.20152, 0.0, 0),
                            (299.828851, 34.99841, 0.0, 0),
                            (299.291455, 35.242368, 0.0, 0),
                            (299.479984, 34.965502, 0.0, 0),
                            (299.510127, 34.960327, 15.5469999313, 0),
                            (299.308515, 35.165529, 15.0059995651, 0),
                            (299.884478, 34.978454, 0.0, 0),
                            (299.709162, 35.218112, 13.3520002365, 0),
                            (299.860889, 35.381485, 14.9130001068, 0)]

        table_cat_1 = Table(rows=table_cat_1_data, names=('obs_ra', 'obs_dec', 'obs_mag', 'flags'), dtype=('f8', 'f8', 'f8', 'i2'))

        table_cat_2_data = [(299.291366, 35.242404, 14.3199996948, 0),
                            (299.304084, 35.201634, 13.8500003815, 0),
                            (299.480004, 34.965488, 14.3800001144, 0),
                            (299.308579, 35.165495, 14.8900003433, 0),
                            (299.828851, 34.998407, 14.5, 0),
                            (299.510143, 34.960303, 14.4499998093, 0),
                            (299.709139, 35.218109, 12.7700004578, 0),
                            (299.860871, 35.381474, 14.0799999237, 0)]

        table_cat_2 = Table(rows=table_cat_2_data, names=('RAJ2000', 'DEJ2000', 'r2mag', 'fl'), dtype=('f8', 'f8', 'f8', 'i2'))

        cross_match_table = cross_match(table_cat_1, table_cat_2, "PPMXL")

        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 1', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 2', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA diff', num_to_check=7, precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 1', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 2', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec diff', num_to_check=7, precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 1', num_to_check=7, precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 2', num_to_check=7, precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag err', num_to_check=7, precision=2)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag diff', 7)

    def test_cross_match_UCAC_shorterThan_testFITS(self):
        # test with cat 1 as longer test FITS table values and cat 2 as shorter UCAC table values to test cat reordering NOTE: UCAC not UCAC4 tested here...need to add a test for something other than a variation of PPMXL or UCAC.
        # also tests filtering of poor cross matches

        expected_cross_match_table_data = [(299.291366, 299.291455, 8.9000e-5, 35.242404, 35.242368, 3.6000e-05, 14.3199996948, 0.0, 0.03, 14.3199996948),
                                           (299.304084, 299.303973, 1.11e-04, 35.201634, 35.20152, 1.1400e-04, 13.8500003815, 0.0, 0.05, 13.8500003815),
                                           (299.480004, 299.479984, 2.0000e-05, 34.965488, 34.965502, 1.4000e-05, 14.3800001144, 0.0, 0.03, 14.3800001144),
                                           (299.308579, 299.308515, 6.4000e-05, 35.165495, 35.165529, 3.4000e-05, 14.8900003433, 15.0059995651, 0.02, 0.115999),
                                           (299.828851, 299.828851, 0.0, 34.998407, 34.99841, 3.0000e-06, 14.5, 0.0, 0.01, 14.5),
                                           (299.510143, 299.510127, 1.6000e-05, 34.960303, 34.960327, 2.4000e-05, 14.4499998093, 15.5469999313, 0.05, 1.097000),
                                           (299.709139, 299.709162, 2.3000e-05, 35.218109, 35.218112, 3.0000e-06, 12.7700004578, 13.3520002365, 0.0, 0.582000),
                                           (299.860871, 299.860889, 1.8000e-05, 35.381474, 35.381485, 1.1000e-05, 14.0799999237, 14.9130001068, 0.0, 0.833000)]

        expected_cross_match_table = Table(rows=expected_cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff', 'Dec Cat 1',
                                                                                        'Dec Cat 2', 'Dec diff', 'r mag Cat 1', 'r mag Cat 2',
                                                                                        'r mag err', 'r mag diff'), dtype=('f8', 'f8', 'f8', 'f8',
                                                                                                                           'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))

        table_cat_1_data = [(299.303973, 35.20152, 0.0, 0),
                            (299.828851, 34.99841, 0.0, 0),
                            (299.291455, 35.242368, 0.0, 0),
                            (299.479984, 34.965502, 0.0, 0),
                            (299.510127, 34.960327, 15.5469999313, 0),
                            (299.308515, 35.165529, 15.0059995651, 0),
                            (299.884478, 34.978454, 0.0, 0),
                            (299.709162, 35.218112, 13.3520002365, 0),
                            (299.860889, 35.381485, 14.9130001068, 0)]

        table_cat_1 = Table(rows=table_cat_1_data, names=('obs_ra', 'obs_dec', 'obs_mag', 'flags'), dtype=('f8', 'f8', 'f8', 'i2'))

        table_cat_2_data = [(299.291366, 35.242404, 14.3199996948, 3, 0),
                            (299.304084, 35.201634, 13.8500003815, 5, 0),
                            (299.480004, 34.965488, 14.3800001144, 3, 0),
                            (299.308579, 35.165495, 14.8900003433, 2, 0),
                            (299.828851, 34.998407, 14.5, 1, 0),
                            (299.510143, 34.960303, 14.4499998093, 5, 0),
                            (299.709139, 35.218109, 12.7700004578, 0, 0),
                            (299.860871, 35.381474, 14.0799999237, 0, 0)]

        table_cat_2 = Table(rows=table_cat_2_data, names=('RAJ2000', 'DEJ2000', 'rmag', 'e_rmag', 'flags'), dtype=('f8', 'f8', 'f8', 'f8', 'i2'))

        cross_match_table = cross_match(table_cat_1, table_cat_2, "UCAC")

        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 1', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 2', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA diff', num_to_check=7, precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 1', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 2', 7)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec diff', num_to_check=7, precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 1', num_to_check=7, precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 2', num_to_check=7, precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag err', num_to_check=7, precision=2)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag diff', 7)

    def test_cross_match_filtering(self):
        # test filtering of poor catalog cross matches

        expected_cross_match_table_data = [(299.480004, 299.479984, 2.0000e-05, 34.965488, 34.965502, 1.4000e-05, 14.3800001144, 0.0, 0.0, 14.3800001144),
                                           (299.308579, 299.308515, 6.4000e-05, 35.165495, 35.165529, 3.4000e-05, 14.8900003433, 15.0059995651, 0.0, 0.115999),
                                           (299.828851, 299.828851, 0.0, 34.998407, 34.99841, 3.0000e-06, 14.5, 0.0, 0.0, 14.5),
                                           (299.709139, 299.709162, 2.3000e-05, 35.218109, 35.218112, 3.0000e-06, 12.7700004578, 13.3520002365, 0.0, 0.582000),
                                           (299.860871, 299.860889, 1.8000e-05, 35.381474, 35.381485, 1.1000e-05, 14.0799999237, 14.9130001068, 0.0, 0.833000)]

        expected_cross_match_table = Table(rows=expected_cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff', 'Dec Cat 1',
                                                                                        'Dec Cat 2', 'Dec diff', 'r mag Cat 1', 'r mag Cat 2',
                                                                                        'r mag err', 'r mag diff'), dtype=('f8', 'f8', 'f8', 'f8',
                                                                                                                           'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))

        table_cat_1_data = [(299.303973, 35.20152, 0.0, 0),
                            (299.828851, 34.99841, 0.0, 0),
                            (299.291455, 35.242368, 0.0, 0),
                            (299.479984, 34.965502, 0.0, 0),
                            (299.510127, 34.960327, 15.5469999313, 0),
                            (299.308515, 35.165529, 15.0059995651, 0),
                            (299.884478, 34.978454, 0.0, 0),
                            (299.709162, 35.218112, 13.3520002365, 0),
                            (299.860889, 35.381485, 14.9130001068, 0),
                            (299.315295, 35.069564, 0.0, 0),
                            (299.321592, 35.351089, 14.0190000534, 0)]

        table_cat_1 = Table(rows=table_cat_1_data, names=('obs_ra', 'obs_dec', 'obs_mag', 'flags'), dtype=('f8', 'f8', 'f8', 'i2'))

        table_cat_2_data = [(299.291366, 35.242404, 14.3199996948, 1),
                            (299.304084, 35.201634, 13.8500003815, 1),
                            (299.480004, 34.965488, 14.3800001144, 0),
                            (299.308579, 35.165495, 14.8900003433, 0),
                            (299.828851, 34.998407, 14.5, 0),
                            (299.510143, 34.960303, 14.4499998093, 1),
                            (299.709139, 35.218109, 12.7700004578, 0),
                            (299.860871, 35.381474, 14.0799999237, 0),
                            (299.31235, 35.07259, 14.8500003815, 0),
                            (299.362172, 35.351208, 14.2600002289, 1)]

        table_cat_2 = Table(rows=table_cat_2_data, names=('RAJ2000', 'DEJ2000', 'r2mag', 'fl'), dtype=('f8', 'f8', 'f8', 'i2'))

        cross_match_table = cross_match(table_cat_1, table_cat_2, "PPMXL")

        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 1', num_to_check=4)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 2', num_to_check=4)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA diff', num_to_check=4, precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 1', 4)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 2', 4)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec diff', num_to_check=4, precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 1', num_to_check=4, precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 2', num_to_check=4, precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag diff', 4)

    def test_cross_match_GAIA_longerThan_testFITS(self):
        # test with cat 1 as longer GAIA table values and cat 2 as shorter test FITS table values

        expected_cross_match_table_data = [(299.303973, 299.304084, 1.11e-04, 35.20152, 35.201634, 1.1400e-04, 0.0, 13.8500003815, 0.05, 13.8500003815),
                                           (299.828851, 299.828851, 0.0, 34.99841, 34.998407, 3.0000e-06, 0.0, 14.5, 0.01, 14.5),
                                           (299.291455, 299.291366, 8.9000e-5, 35.242368, 35.242404, 3.6000e-05, 0.0, 14.3199996948, 0.03, 14.3199996948),
                                           (299.510127, 299.510143, 1.6000e-05, 34.960327, 34.960303, 2.4000e-05, 15.5469999313, 14.4499998093, 0.05, 1.097000),
                                           (299.308515, 299.308579, 6.4000e-05, 35.165529, 35.165495, 3.4000e-05, 15.0059995651, 14.8900003433, 0.02, 0.115999),
                                           (299.709162, 299.709139, 2.3000e-05, 35.218112, 35.218109, 3.0000e-06, 13.3520002365, 12.7700004578, 0.0, 0.582000),
                                           (299.860889, 299.860871, 1.8000e-05, 35.381485, 35.381474, 1.1000e-05, 14.9130001068, 14.0799999237, 0.0, 0.833000)]

        expected_cross_match_table = Table(rows=expected_cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff',
                                                                                        'Dec Cat 1', 'Dec Cat 2', 'Dec diff',
                                                                                        'r mag Cat 1', 'r mag Cat 2', 'r mag err',
                                                                                        'r mag diff'), dtype=('f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))

        table_cat_1_data = [(299.303973, 35.20152, 0.0, 0),
                            (299.828851, 34.99841, 0.0, 0),
                            (299.291455, 35.242368, 0.0, 0),
                            (299.510127, 34.960327, 15.5469999313, 0),
                            (299.308515, 35.165529, 15.0059995651, 0),
                            (299.709162, 35.218112, 13.3520002365, 0),
                            (299.860889, 35.381485, 14.9130001068, 0)]

        table_cat_1 = Table(rows=table_cat_1_data, names=('obs_ra', 'obs_dec', 'obs_mag', 'flags'), dtype=('f8', 'f8', 'f8', 'i2'))

        table_cat_2_data = [(299.291366, 35.242404, 14.3199996948, 3, 0),
                            (299.304084, 35.201634, 13.8500003815, 5, 0),
                            (299.480004, 34.965488, 14.3800001144, 3, 0),
                            (299.308579, 35.165495, 14.8900003433, 2, 0),
                            (299.828851, 34.998407, 14.5, 1, 0),
                            (299.510143, 34.960303, 14.4499998093, 5, 0),
                            (299.709139, 35.218109, 12.7700004578, 0, 0),
                            (299.860871, 35.381474, 14.0799999237, 0, 0)]

        table_cat_2 = Table(rows=table_cat_2_data, names=('RAJ2000', 'DEJ2000', 'Gmag', 'e_Gmag', 'Dup'), dtype=('f8', 'f8', 'f8', 'f8', 'i2'))

        cross_match_table = cross_match(table_cat_1, table_cat_2, cat_name='GAIA-DR2')

        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 1')
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA Cat 2')
        self.compare_tables(expected_cross_match_table, cross_match_table, 'RA diff', precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 1')
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec Cat 2')
        self.compare_tables(expected_cross_match_table, cross_match_table, 'Dec diff', precision=9)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 1', precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag Cat 2', precision=10)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag err', precision=2)
        self.compare_tables(expected_cross_match_table, cross_match_table, 'r mag diff')


    def test_cross_match_GAIA_DR4_same_as_GAIA_DR3(self):
        fits_table_data = [(299.303973, 35.20152, 15.1, 0),
                           (299.828851, 34.99841, 15.2, 0),
                           (299.291455, 35.242368, 15.3, 0),
                           (299.510127, 34.960327, 15.5469999313, 0),
                           (299.308515, 35.165529, 15.0059995651, 0),
                           (299.709162, 35.218112, 13.3520002365, 0),
                           (299.860889, 35.381485, 14.9130001068, 0)]
        fits_table = Table(rows=fits_table_data, names=('obs_ra', 'obs_dec', 'obs_mag', 'flags'), dtype=('f8', 'f8', 'f8', 'i2'))
        cat_table_data = [(299.291366, 35.242404, 14.3199996948, 3, 0),
                          (299.304084, 35.201634, 13.8500003815, 5, 0),
                          (299.480004, 34.965488, 14.3800001144, 3, 0),
                          (299.308579, 35.165495, 14.8900003433, 2, 0),
                          (299.828851, 34.998407, 14.5, 1, 0),
                          (299.510143, 34.960303, 14.4499998093, 5, 0),
                          (299.709139, 35.218109, 12.7700004578, 0, 0),
                          (299.860871, 35.381474, 14.0799999237, 0, 0)]
        cat_table = Table(rows=cat_table_data, names=('RAJ2000', 'DEJ2000', 'Gmag', 'e_Gmag', 'Dup'), dtype=('f8', 'f8', 'f8', 'f8', 'i2'))

        # With the catalog longer, and then shorter, than the table of detections
        for num_cat_rows, expected_num_matches in ((8, 7), (5, 4)):
            dr3_table = cross_match(fits_table, cat_table[:num_cat_rows], cat_name='GAIA-DR3')
            dr4_table = cross_match(fits_table, cat_table[:num_cat_rows], cat_name='GAIA-DR4')

            self.assertEqual(expected_num_matches, len(dr4_table))
            self.assertEqual(dr3_table.colnames, dr4_table.colnames)
            for column in dr3_table.colnames:
                assert_allclose(dr3_table[column], dr4_table[column], err_msg=column)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table')
    @patch('photometrics.catalog_subs.get_gaia_archive_catalog_table')
    def test_call_cross_match_and_zeropoint_with_GAIADR4(self, mock_archive, mock_vizier):
        # GAIA-DR4 must be fetched from the ESA Gaia archive and matched on its epoch 2000.0 positions
        positions = [(299.30, 35.20), (299.82, 35.00), (299.29, 35.24), (299.51, 34.96), (299.70, 35.22)]
        gmags = [14.0, 14.5, 15.0, 15.5, 16.0]
        header = {'field_center_ra': 299.55, 'field_center_dec': 35.10, 'field_width': '15.0m', 'field_height': '15.0m'}
        table = Table({'obs_ra': [ra for ra, dec in positions], 'obs_dec': [dec for ra, dec in positions],
                       'obs_mag': [gmag - 2.0 for gmag in gmags], 'flags': [0] * 5})
        cat_table = Table({'RAJ2000': [ra + 2e-5 for ra, dec in positions], 'DEJ2000': [dec - 2e-5 for ra, dec in positions],
                           'Gmag': gmags, 'e_Gmag': [0.002] * 5, 'Dup': [0] * 5})
        mock_archive.return_value = (cat_table, 'GAIA-DR4')

        results = call_cross_match_and_zeropoint((header, table), cat_name='GAIA-DR4', rmag_limit='<=18.0')
        cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, cat_name = results[3:]

        mock_archive.assert_called_once_with(299.55, 35.10, '15.0m', '15.0m', 'GAIA-DR4', 10000, '<=18.0')
        mock_vizier.assert_not_called()
        self.assertEqual('GAIA-DR4', cat_name)
        self.assertEqual(5, len(cross_match_table))
        self.assertAlmostEqual(2.0, avg_zeropoint, 7)
        self.assertAlmostEqual(0.0, std_zeropoint, 7)
        self.assertEqual(5, count)
        self.assertEqual(5, num_in_calc)

    def test_get_zeropoint(self):
        # test zeropoint calculation

        expected_avg_zeropoint = 0.8520

        expected_std_zeropoint = 0.1745

        expected_count = 3

        expected_num_in_calc = 3

        cross_match_table_data = [(299.510143, 299.510127, 1.6000e-05, 34.960303, 34.960327, 2.4000e-05, 14.4499998093, 15.5469999313, 0.05, 1.097000),
                                  (299.860871, 299.860889, 1.8000e-05, 35.381474, 35.381485, 1.1000e-05, 14.0799999237, 14.9130001068, 0.03, 0.833000),
                                  (299.789005, 299.788977, 2.8000e-05, 34.983303, 34.98333, 2.7000e-05, 14.5200004578, 13.795999527, 0.03, 0.724000)]

        cross_match_table = Table(rows=cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff', 'Dec Cat 1', 'Dec Cat 2', 'Dec diff',
                                                                      'r mag Cat 1', 'r mag Cat 2', 'r mag err', 'r mag diff'), dtype=('f8', 'f8', 'f8',
                                                                                                                                       'f8', 'f8', 'f8', 'f8', 'f8',
                                                                                                                                       'f8', 'f8'))

        avg_zeropoint, std_zeropoint, count, num_in_calc = get_zeropoint(cross_match_table, std_zeropoint_tolerance=0.2)

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 4)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 4)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)

    def test_get_zeropoint_larger_dataset(self):
        # test zeropoint calculation

        expected_avg_zeropoint = 0.095078815789473692

        expected_std_zeropoint = 0.0212772458577

        expected_count = 4

        expected_num_in_calc = 4

        cross_match_table_data = [(299.308579, 299.308515, 6.4000e-05, 35.165495, 35.165529, 3.4000e-05, 14.8900003433, 15.0059995651, 0.03, 0.115999),
                                  (299.510143, 299.510127, 1.6000e-05, 34.960303, 34.960327, 2.4000e-05, 14.4499998093, 15.5469999313, 0.05, 1.097000),
                                  (299.709139, 299.709162, 2.3000e-05, 35.218109, 35.218112, 3.0000e-06, 12.7700004578, 13.3520002365, 0.03, 0.582000),
                                  (299.860871, 299.860889, 1.8000e-05, 35.381474, 35.381485, 1.1000e-05, 14.0799999237, 14.9130001068, 0.02, 0.833000),
                                  (299.480459, 299.480473, 1.4000e-05, 35.211664, 35.211664, 0.0, 14.1800003052, 14.2910003662, 0.01, 0.111000),
                                  (299.497849, 299.497893, 4.4000e-05, 35.414674, 35.4147, 2.6000e-05, 13.5900001526, 13.6560001373, 0.05, 0.066000),
                                  (299.786581, 299.786549, 3.2000e-05, 35.349776, 35.349781, 5.0000e-06, 14.1000003815, 14.1780004501, 0.0, 0.078000),
                                  (299.759237, 299.75918, 5.7000e-05, 35.256782, 35.256786, 4.0000e-06, 13.0900001526, 14.3479995728, 0.0, 1.258000),
                                  (299.789005, 299.788977, 2.8000e-05, 34.983303, 34.98333, 2.7000e-05, 14.5200004578, 13.795999527, 0.06, 0.724000),
                                  (299.999005, 299.998977, 2.8000e-05, 34.223303, 34.22333, 2.7000e-05, 14.5200004578, 0.0, 0.08, 14.5200004578)]

        cross_match_table = Table(rows=cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff', 'Dec Cat 1', 'Dec Cat 2', 'Dec diff', 'r mag Cat 1', 'r mag Cat 2', 'r mag err', 'r mag diff'), dtype=('f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))

        avg_zeropoint, std_zeropoint, count, num_in_calc = get_zeropoint(cross_match_table, std_zeropoint_tolerance=0.1)

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 4)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 4)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)

    def test_get_zeropoint_inconclusive_value(self):
        # test zeropoint calculation

        expected_avg_zeropoint = 40.0

        expected_std_zeropoint = 10.0

        expected_count = 0

        expected_num_in_calc = 2

        cross_match_table_data = [(209.146558, 209.146514825, 4.3175e-05, -17.450514, -17.4505721629, 5.8163e-05, 13.9300003052, 12.8761520386, 0.01, 1.0538),
                                  (209.107363, 209.107484127, 0.0001, -17.524826, -17.5249530573, 0.0001, 12.8000001907, 17.7864189148, 0.01, 4.9864),
                                  (209.319028, 209.319387053, 0.0004, -17.577961, -17.5778475751, 0.0001, 13.4300003052, 17.4026889801, 0.01, 3.9727)]

        cross_match_table = Table(rows=cross_match_table_data, names=('RA Cat 1', 'RA Cat 2', 'RA diff', 'Dec Cat 1', 'Dec Cat 2', 'Dec diff', 'r mag Cat 1', 'r mag Cat 2', 'r mag err', 'r mag diff'), dtype=('f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8'))

        avg_zeropoint, std_zeropoint, count, num_in_calc = get_zeropoint(cross_match_table, std_zeropoint_tolerance=0.1)

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 4)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 4)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)

    @tag('network')
    def test_call_cross_match_and_zeropoint_with_PPMXL(self):

        expected_avg_zeropoint = 27.389039993231853 - 5.0 # Correcting for 100s exptime

        expected_std_zeropoint = 0.08511636159289811

        expected_count = 12

        expected_num_in_calc = 12

        expected_cat_name = "PPMXL"

        expected_len_cross_match_table = 21

        catfile = os.path.join('photometrics', 'tests', 'oracdr_test_catalog.fits')

        header, table, cat_table, cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, cat_name = call_cross_match_and_zeropoint(catfile, cat_name="PPMXL")

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 7)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 7)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)
        self.assertEqual(expected_cat_name, cat_name)
        self.assertAlmostEqual(expected_len_cross_match_table, len(cross_match_table))

    @tag('network')
    def test_call_cross_match_and_zeropoint_with_UCAC4(self):

        expected_avg_zeropoint = 27.30760348193786 - 5.0 # Correcting for 100s exptime

        expected_std_zeropoint = 0.0818536464006553

        expected_count = 26

        expected_num_in_calc = 26

        expected_cat_name = "UCAC4"

        expected_len_cross_match_table = 56

        catfile = os.path.join('photometrics', 'tests', 'oracdr_test_catalog.fits')

        header, table, cat_table, cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, cat_name = call_cross_match_and_zeropoint(catfile)

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 7)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 7)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)
        self.assertEqual(expected_cat_name, cat_name)
        self.assertAlmostEqual(expected_len_cross_match_table, len(cross_match_table))

    @tag('network')
    def test_call_cross_match_and_zeropoint_with_GAIADR2(self):

        expected_avg_zeropoint = 27.368678593401157 - 5.0 # Correcting for 100s exptime

        expected_std_zeropoint = 0.018250135920613784

        expected_count = 10

        expected_num_in_calc = 10

        expected_cat_name = "GAIA-DR2"

        expected_len_cross_match_table = 20

        catfile = os.path.join('photometrics', 'tests', 'oracdr_test_catalog.fits')

        header, table, cat_table, cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, cat_name = call_cross_match_and_zeropoint(catfile, cat_name='GAIA-DR2')

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 7)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 7)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)
        self.assertEqual(expected_cat_name, cat_name)
        self.assertAlmostEqual(expected_len_cross_match_table, len(cross_match_table))

    @skip("Defunct catalog / needs mock")
    def test_call_with_diff_test_cat_force_to_UCAC4(self):
        """test the call with a different FITS catalog file that will return an empty vizier query table for the PPMXL
        catalog and a zeropoint already in the header, so that the computed avg_zeropoint is the difference between
        the FITS catalog ZP (in the header) and the Vizier catalog computed ZP
        """

        expected_avg_zeropoint = 0.27694574038664266

        expected_std_zeropoint = 0.0857936711126839

        expected_count = 9

        expected_num_in_calc = 9

        expected_cat_name = "UCAC4"

        expected_len_cross_match_table = 19

        catfile = os.path.join('photometrics', 'tests', 'CatalogFiles', 'cpt1m010-kb70-20160210-0365-e90_cat.fits')

        header, table, cat_table, cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, cat_name = call_cross_match_and_zeropoint(catfile, cat_name="PPMXL")

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 8)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 8)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)
        self.assertEqual(expected_cat_name, cat_name)
        self.assertAlmostEqual(expected_len_cross_match_table, len(cross_match_table))

    @tag('network')
    def test_call_with_diff_test_cat_UCAC4(self):
        # test the call with a different FITS catalog file and the default UCAC4 catalog

        expected_avg_zeropoint = 27.29694970829 - 2.5*log10(15) # correct for exptime

        expected_std_zeropoint = 0.05121124525367079

        expected_count = 8

        expected_num_in_calc = 8

        expected_cat_name = "UCAC4"

        expected_len_cross_match_table = 16

        catfile = os.path.join('photometrics', 'tests', 'CatalogFiles', 'elp1m008-fl05-20160217-0218-e90_cat.fits')

        header, table, cat_table, cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, cat_name = call_cross_match_and_zeropoint(catfile)

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 7)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 7)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)
        self.assertEqual(expected_cat_name, cat_name)
        self.assertAlmostEqual(expected_len_cross_match_table, len(cross_match_table))

    @tag('network')
    def test_call_with_diff_test_cat_PPMXL(self):
        # test the call with a different FITS catalog file and the default UCAC4 catalog

        expected_avg_zeropoint = 27.09466082586 - 2.5*log10(15) # correct for exptime

        expected_std_zeropoint = 0.064360751790

        expected_count = 5

        expected_num_in_calc = 5

        expected_cat_name = "PPMXL"

        expected_len_cross_match_table = 8

        catfile = os.path.join('photometrics', 'tests', 'CatalogFiles', 'elp1m008-fl05-20160217-0218-e90_cat.fits')

        header, table, cat_table, cross_match_table, avg_zeropoint, std_zeropoint, count, num_in_calc, cat_name = call_cross_match_and_zeropoint(catfile, cat_name="PPMXL")

        self.assertAlmostEqual(expected_avg_zeropoint, avg_zeropoint, 7)
        self.assertAlmostEqual(expected_std_zeropoint, std_zeropoint, 7)
        self.assertAlmostEqual(expected_count, count, 1)
        self.assertAlmostEqual(expected_num_in_calc, num_in_calc, 1)
        self.assertEqual(expected_cat_name, cat_name)
        self.assertAlmostEqual(expected_len_cross_match_table, len(cross_match_table))

    @skipIf(True, "write test for no internet")
    def test_vizier_down(self):
        self.fail("write test for no internet")


class TestVizierFailover(SimpleTestCase):
    """get_vizier_catalog_table() should work along the mirror list when a server
    fails or answers empty, and keep using the server that answered."""

    servers = ('vizier.cfa.harvard.edu', 'vizier.cds.unistra.fr', 'vizier.idia.ac.za', 'vizier.nao.ac.jp', 'vizier.hia.nrc.ca')

    def setUp(self):
        # astroquery.vizier.Vizier is an instance; get_vizier_catalog_table() calls it to make
        # fresh instances, so the class must be patched for the mock to be seen
        from astroquery.vizier.core import VizierClass
        from requests.exceptions import ConnectTimeout, ReadTimeout
        self.Vizier = VizierClass
        self.connect_timeout = ConnectTimeout("Connection to vizier timed out. (connect timeout=60)")
        self.read_timeout = ReadTimeout("Read timed out")
        self.calls = []

    def make_result(self, num_rows=3):
        table = Table({'RAJ2000': [228.3] * num_rows, 'DEJ2000': [38.4] * num_rows,
                       'Gmag': [15.0] * num_rows, 'e_Gmag': [0.01] * num_rows,
                       'r2mag': [15.0] * num_rows}, masked=True)
        return [table]

    def scripted_query(self, responses):
        """Return a fake Vizier.query_region that records (server, catalog) per
        call and plays back <responses> in order (exceptions are raised)."""
        responses = list(responses)

        def fake_query_region(service, *args, **kwargs):
            self.calls.append((service.VIZIER_SERVER, kwargs.get('catalog')))
            response = responses.pop(0)
            if isinstance(response, Exception):
                raise response
            return response
        return fake_query_region

    def test_connect_timeout_moves_from_cfa_to_cds(self):
        fake = self.scripted_query([self.connect_timeout, self.make_result()])
        with patch.object(self.Vizier, 'query_region', new=fake):
            cat_table, cat_name = get_vizier_catalog_table(228.33, 38.40, "4.5m", "3.0m", "GAIA-DR3")

        self.assertEqual('GAIA-DR3', cat_name)
        self.assertEqual(3, len(cat_table))
        self.assertEqual([(self.servers[0], 'I/355/gaiadr3'), (self.servers[1], 'I/355/gaiadr3')], self.calls)

    def test_all_mirrors_unreachable_raises(self):
        from requests.exceptions import ConnectionError
        fake = self.scripted_query([self.connect_timeout, self.read_timeout, self.connect_timeout, self.read_timeout, ConnectionError("refused")])
        with patch.object(self.Vizier, 'query_region', new=fake), \
                self.assertRaises(ConnectionError) as cm:
            get_vizier_catalog_table(228.33, 38.40, "4.5m", "3.0m", "GAIA-DR3")

        self.assertIn('any Vizier server', str(cm.exception))
        self.assertEqual(list(self.servers), [server for server, _ in self.calls])

    def test_empty_answer_moves_to_next_mirror(self):
        fake = self.scripted_query([[], self.make_result(2)])
        with patch.object(self.Vizier, 'query_region', new=fake):
            cat_table, cat_name = get_vizier_catalog_table(228.33, 38.40, "4.5m", "3.0m", "GAIA-DR3")

        self.assertEqual('GAIA-DR3', cat_name)
        self.assertEqual(2, len(cat_table))
        self.assertEqual(list(self.servers[:2]), [server for server, _ in self.calls])

    def test_empty_everywhere_falls_back_to_other_catalog_on_same_server(self):
        fake = self.scripted_query([[], [], [], [], [], self.make_result(4)])
        with patch.object(self.Vizier, 'query_region', new=fake):
            cat_table, cat_name = get_vizier_catalog_table(228.33, 38.40, "4.5m", "3.0m", "GAIA-DR3")

        self.assertEqual('PPMXL', cat_name)
        self.assertEqual(4, len(cat_table))
        self.assertEqual(6, len(self.calls))
        self.assertEqual((self.servers[-1], 'I/317'), self.calls[-1])


class TestGetGaiaArchiveCatalogTable(SimpleTestCase):
    """get_gaia_archive_catalog_table() with the ESA Gaia archive mocked (apart
    from the one network test)"""

    def setUp(self):
        self.ra = 228.33
        self.dec = 38.40
        # A 12'x6' box has half-sizes of 0.1 and 0.05 deg and is enclosed by a 0.111803 deg cone
        self.width = '12m'
        self.height = '6m'
        self.expected_columns = ['RA_ICRS', 'DE_ICRS', 'e_RA_ICRS', 'e_DE_ICRS', 'pmRA', 'pmDE', 'e_pmRA', 'e_pmDE',
                                 'RAJ2000', 'DEJ2000', 'e_RAJ2000', 'e_DEJ2000', 'Gmag', 'e_Gmag', 'Dup']

    def make_result(self, num_rows=5):
        """Archive answer for the cone. The offsets on the sky (deg) from the center
        of the stars are: (0, 0), (+0.09, 0), (+0.105, 0), (0, +0.06) and
        (-0.095, -0.045), so the 3rd and 4th are inside the cone but outside the box.
        The 2nd is further than the box half-width from the center in RA itself"""
        cos_dec = cos(radians(self.dec))
        offsets = [(0.0, 0.0), (0.09, 0.0), (0.105, 0.0), (0.0, 0.06), (-0.095, -0.045)][:num_rows]
        table = Table(masked=True)
        table['ra'] = [(self.ra + d_ra / cos_dec) % 360.0 for d_ra, d_dec in offsets] * u.deg
        table['dec'] = [self.dec + d_dec for d_ra, d_dec in offsets] * u.deg
        table['ra_error'] = array([0.02, 0.03, 0.04, 0.05, 0.06][:num_rows], dtype='f4') * u.mas
        table['dec_error'] = array([0.03, 0.04, 0.05, 0.06, 0.07][:num_rows], dtype='f4') * u.mas
        table['pmra'] = [-10.0, 5.0, 0.5, 1.5, -2.5][:num_rows] * u.mas / u.yr
        table['pmdec'] = [3.0, -6.0, 1.0, 2.0, 4.0][:num_rows] * u.mas / u.yr
        table['pmra_error'] = array([0.02, 0.03, 0.04, 0.05, 0.06][:num_rows], dtype='f4') * u.mas / u.yr
        table['pmdec_error'] = array([0.03, 0.04, 0.05, 0.06, 0.07][:num_rows], dtype='f4') * u.mas / u.yr
        table['phot_g_mean_mag'] = array([15.0, 16.0, 17.0, 17.5, 17.9][:num_rows], dtype='f4') * u.mag
        table['phot_g_mean_flux'] = [20000.0, 8000.0, 3000.0, 2000.0, 1000.0][:num_rows] * u.electron / u.s
        table['phot_g_mean_flux_error'] = array([20.0, 16.0, 9.0, 8.0, 5.0][:num_rows], dtype='f4') * u.electron / u.s
        return table

    def fetch(self, response, **kwargs):
        """Call get_gaia_archive_catalog_table() with astroquery.gaia replaced by a
        mock (so the import does not contact the archive) which answers with
        <response> (raised if it is an exception). The mock Gaia object is
        kept in self.gaia"""
        self.gaia = MagicMock()
        if isinstance(response, Exception):
            self.gaia.launch_job_async.return_value.get_results.side_effect = response
        else:
            self.gaia.launch_job_async.return_value.get_results.return_value = response
        with patch.dict('sys.modules', {'astroquery.gaia': MagicMock(Gaia=self.gaia)}):
            return get_gaia_archive_catalog_table(self.ra, self.dec, self.width, self.height, **kwargs)

    def query(self):
        return self.gaia.launch_job_async.call_args[0][0]

    def test_query(self):
        expected_query = ("SELECT ra, dec, ra_error, dec_error, pmra, pmdec, pmra_error, pmdec_error, phot_g_mean_mag,"
                          " phot_g_mean_flux, phot_g_mean_flux_error FROM gaiadr4.gaia_source"
                          " WHERE 1 = CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', 228.330000, 38.400000, 0.111803))"
                          " AND phot_g_mean_mag <= 18.0"
                          " AND pmra IS NOT NULL AND astrometric_gof_al < 8 AND astrometric_sigma5d_max < 5"
                          " AND unreliable_astrometry = 'false'")

        _, cat_name = self.fetch(self.make_result())

        self.assertEqual('GAIA-DR4', cat_name)
        self.assertEqual(1, self.gaia.launch_job_async.call_count)
        self.assertEqual(expected_query, self.query())

    def test_query_width_and_height_units(self):
        self.width = '0.2d'
        self.height = '360s'

        self.fetch(self.make_result())

        self.assertIn("CIRCLE('ICRS', 228.330000, 38.400000, 0.111803)", self.query())

    def test_query_magnitude_limits(self):
        for rmag_limit, expected_condition in (('<20.5', ' AND phot_g_mean_mag < 20.5 AND '),
                                               (' <= 16 ', ' AND phot_g_mean_mag <= 16.0 AND '),
                                               ('>=12.5', ' AND phot_g_mean_mag >= 12.5 AND ')):
            self.fetch(self.make_result(), rmag_limit=rmag_limit)

            self.assertIn(expected_condition, self.query())

    def test_bad_magnitude_limit_raises(self):
        for rmag_limit in ('10..18', '<=18.0 OR 1=1', 'faint', ''):
            with self.assertRaises(ValueError):
                self.fetch(self.make_result(), rmag_limit=rmag_limit)

            self.gaia.launch_job_async.assert_not_called()

    def test_unsupported_catalog_raises(self):
        with self.assertRaises(ValueError):
            self.fetch(self.make_result(), cat_name='GAIA-DR3')

        self.gaia.launch_job_async.assert_not_called()

    def test_columns_and_units(self):
        expected_units = [u.deg, u.deg, u.mas, u.mas, u.mas / u.yr, u.mas / u.yr, u.mas / u.yr, u.mas / u.yr,
                          u.deg, u.deg, u.mas, u.mas, u.mag, u.mag, None]

        cat_table, _ = self.fetch(self.make_result(1))

        self.assertEqual(self.expected_columns, cat_table.colnames)
        self.assertEqual(expected_units, [cat_table[column].unit for column in cat_table.colnames])
        self.assertEqual(1, len(cat_table))
        row = cat_table[0]
        self.assertAlmostEqual(self.ra, row['RA_ICRS'], 9)
        self.assertAlmostEqual(self.dec, row['DE_ICRS'], 9)
        self.assertAlmostEqual(0.02, row['e_RA_ICRS'], 6)
        self.assertAlmostEqual(0.03, row['e_DE_ICRS'], 6)
        self.assertAlmostEqual(-10.0, row['pmRA'], 9)
        self.assertAlmostEqual(3.0, row['pmDE'], 9)
        self.assertAlmostEqual(0.02, row['e_pmRA'], 6)
        self.assertAlmostEqual(0.03, row['e_pmDE'], 6)
        self.assertAlmostEqual(15.0, row['Gmag'], 6)
        self.assertEqual(0, row['Dup'])

    def test_magnitude_error_from_flux(self):
        # 2.5 / ln(10) * flux error / flux
        expected_e_gmag = [1.0857362e-3, 2.1714724e-3, 5.4286810e-3]

        cat_table, _ = self.fetch(self.make_result())

        assert_allclose(expected_e_gmag, cat_table['e_Gmag'], rtol=1e-6)


    def test_same_columns_as_vizier(self):
        cat_table, _ = self.fetch(self.make_result())

        self.assertEqual(GAIA_VIZIER_COLUMNS, cat_table.colnames)

    def test_same_columns_and_units_as_mock(self):
        # The GAIA-DR4 tests of get_reference_catalog() and cross_match() use
        # mock_get_vizier_catalog_table() in place of this function
        cat_table, _ = self.fetch(self.make_result())
        mock_table, _ = mock_get_vizier_catalog_table(self.ra, self.dec, self.width, self.height)

        self.assertEqual(sorted(cat_table.colnames), sorted(mock_table.colnames))
        for column in cat_table.colnames:
            self.assertEqual(cat_table[column].unit, mock_table[column].unit, msg=column)

    def test_epoch_2000_positions(self):
        # 17.5 years back from the GAIA-DR4 epoch with proper motions of (-10, +3) mas/yr
        expected_ra = self.ra + 10.0 * 17.5 / 3.6e6 / cos(radians(self.dec))
        expected_dec = self.dec - 3.0 * 17.5 / 3.6e6
        expected_e_ra = sqrt(0.02**2 + (0.02 * 17.5)**2)
        expected_e_dec = sqrt(0.03**2 + (0.03 * 17.5)**2)

        cat_table, _ = self.fetch(self.make_result(1))

        self.assertAlmostEqual(expected_ra, cat_table['RAJ2000'][0], 10)
        self.assertAlmostEqual(expected_dec, cat_table['DEJ2000'][0], 10)
        self.assertAlmostEqual(expected_e_ra, cat_table['e_RAJ2000'][0], 6)
        self.assertAlmostEqual(expected_e_dec, cat_table['e_DEJ2000'][0], 6)
        # The catalog epoch position is left alone
        self.assertAlmostEqual(self.ra, cat_table['RA_ICRS'][0], 10)
        self.assertAlmostEqual(self.dec, cat_table['DE_ICRS'][0], 10)

    def test_trimmed_to_box(self):
        cos_dec = cos(radians(self.dec))
        expected_ra = [self.ra, self.ra + 0.09 / cos_dec, self.ra - 0.095 / cos_dec]
        expected_dec = [self.dec, self.dec, self.dec - 0.045]

        cat_table, _ = self.fetch(self.make_result())

        self.assertEqual(3, len(cat_table))
        assert_allclose(expected_ra, cat_table['RA_ICRS'], rtol=1e-12)
        assert_allclose(expected_dec, cat_table['DE_ICRS'], rtol=1e-12)
        assert_allclose([15.0, 16.0, 17.9], cat_table['Gmag'], rtol=1e-6)

    def test_trimmed_to_box_across_ra_zero(self):
        self.ra = 0.01

        cat_table, _ = self.fetch(self.make_result())

        self.assertEqual(3, len(cat_table))
        assert_allclose([15.0, 16.0, 17.9], cat_table['Gmag'], rtol=1e-6)

    def test_propagates_from_catalog_epoch(self):
        cat_table, cat_name = self.fetch(self.make_result(1))

        ref_table = propagate_gaia_positions(cat_table, 2027.5, GAIA_CATALOG_EPOCHS[cat_name])

        self.assertAlmostEqual(self.ra - 10.0 * 10.0 / 3.6e6 / cos(radians(self.dec)), ref_table['ra'][0], 10)
        self.assertAlmostEqual(self.dec + 3.0 * 10.0 / 3.6e6, ref_table['dec'][0], 10)
        self.assertAlmostEqual(sqrt(0.02**2 + (0.02 * 10.0)**2) / 3.6e6, ref_table['e_ra'][0], 12)
        self.assertAlmostEqual(15.0, ref_table['mag'][0], 6)
        self.assertAlmostEqual(1.0857362e-3, ref_table['e_mag'][0], 9)

    def test_empty_answer(self):
        cat_table, cat_name = self.fetch(self.make_result(0))

        self.assertEqual('GAIA-DR4', cat_name)
        self.assertEqual(0, len(cat_table))
        self.assertEqual(self.expected_columns, cat_table.colnames)

    def test_failed_job_raises(self):
        # astroquery raises this for an asynchronous job which ends in the ERROR phase
        with self.assertRaises(ConnectionError) as cm:
            self.fetch(SystemError("Query timeout"))

        self.assertIn('Could not get GAIA-DR4 from the ESA Gaia archive (SystemError: Query timeout)', str(cm.exception))
        self.assertIn('0.1118 deg radius cone at 228.33000, +38.40000', str(cm.exception))

    def test_timeout_raises(self):
        with self.assertRaises(ConnectionError) as cm:
            self.fetch(TimeoutError("timed out"))

        self.assertIn('ESA Gaia archive (TimeoutError: timed out)', str(cm.exception))

    def test_launch_failure_raises(self):
        from requests.exceptions import HTTPError
        self.gaia = MagicMock()
        self.gaia.launch_job_async.side_effect = HTTPError("Error 500:")

        with patch.dict('sys.modules', {'astroquery.gaia': MagicMock(Gaia=self.gaia)}), \
                self.assertRaises(ConnectionError) as cm:
            get_gaia_archive_catalog_table(self.ra, self.dec, self.width, self.height)

        self.assertIn('ESA Gaia archive (HTTPError: Error 500:)', str(cm.exception))

    @tag('network')
    def test_fetch_from_archive(self):
        half_size = 13.65 / 60.0 / 2.0
        self.ra = 228.33284875
        self.dec = 38.395874166666665

        cat_table, cat_name = get_gaia_archive_catalog_table(self.ra, self.dec, '13.65m', '13.65m')

        self.assertEqual('GAIA-DR4', cat_name)
        self.assertEqual(self.expected_columns, cat_table.colnames)
        self.assertEqual(45, len(cat_table))
        self.assertLessEqual(cat_table['Gmag'].max(), 18.0)
        self.assertLessEqual(abs(cat_table['DE_ICRS'] - self.dec).max(), half_size)
        self.assertLessEqual(abs(cat_table['RA_ICRS'] - self.ra).max() * cos(radians(self.dec)), half_size * 1.01)
        self.assertEqual(0, cat_table['Dup'].sum())
        self.assertTrue((cat_table['e_Gmag'] > 0).all())


class TestGetReferenceCatalog(TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix='tmp_neox_')

        self.header = { 'ra' : 228.33284875,
                        'dec': 38.395874166666665,
                        'width': '4.5m',
                        'height': '3.0m',
                      }
        # Mid-time of the observation and the corresponding TT Julian epoch
        self.epoch = datetime(2026, 7, 12, 12, 43, 0)
        self.epoch_jyear = 2026.52712022
        self.expected_ref_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_228.33+38.40_6.7500mx4.5000m_2026.5271.cat')

        self.remove = True
        self.debug_print = False

    def tearDown(self):
        if self.remove:
            try:
                files_to_remove = glob(os.path.join(self.temp_dir, '*'))
                for file_to_rm in files_to_remove:
                    os.remove(file_to_rm)
            except OSError:
                print("Error removing files in temporary test directory", self.temp_dir)
            try:
                os.rmdir(self.temp_dir)
                if self.debug_print:
                    print("Removed", self.temp_dir)
            except OSError:
                print("Error removing temporary test directory", self.temp_dir)
        else:
            print("Temporary test directory=", self.temp_dir)

    def touch(self, fname, times=None):
        with open(fname, 'a'):
            os.utime(fname, times)

    @tag('network')
    def test_fetch_catalog(self):

        expected_num_sources = 10

        refcat, num_sources = get_reference_catalog(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], epoch=self.epoch)

        self.assertTrue(os.path.exists(self.expected_ref_catalog))
        self.assertEqual(self.expected_ref_catalog, refcat)
        self.assertEqual(expected_num_sources, num_sources)

    def test_fetch_catalog_existing(self):

        self.touch(self.expected_ref_catalog)
        expected_num_sources = -1

        refcat, num_sources = get_reference_catalog(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], epoch=self.epoch)

        self.assertTrue(os.path.exists(self.expected_ref_catalog))
        self.assertEqual(self.expected_ref_catalog, refcat)
        self.assertEqual(expected_num_sources, num_sources)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_Sinistro_SH(self):

        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_122.50-57.75_39.7500mx39.7500m_2026.5271.cat')
        expected_numsrcs = 2

        ra = 122.5
        dec = -57.75
        frame_width = '26.5m'
        frame_height = '26.5m'
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, ra, dec, frame_width, frame_height, cat_name="GAIA-DR2", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(expected_numsrcs, num_ref_srcs)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_Sinistro_NH(self):

        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_0.12+0.75_39.7200mx39.7200m_2026.5271.cat')
        expected_numsrcs = 2

        ra = 0.12345
        dec = 0.752
        frame_width = '26.48m'
        frame_height = '26.48m'
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, ra, dec, frame_width, frame_height, cat_name="GAIA-DR2", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(expected_numsrcs, num_ref_srcs)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_Sinistro_NH_existing(self):

        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_10.12+0.75_39.7200mx39.7200m_2026.5271.cat')
        expected_numsrcs = -1

        self.touch(expected_refcat)
        ra = 10.12345
        dec = 0.752
        frame_width = '26.48m'
        frame_height = '26.48m'
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, ra, dec, frame_width, frame_height, cat_name="GAIA-DR2", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(expected_numsrcs, num_ref_srcs)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_Sinistro_NH_existing_RAwrap(self):

        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_0.12+0.75_39.7200mx39.7200m_2026.5271.cat')
        expected_numsrcs = -1

        self.touch(expected_refcat)
        ra = 0.12345
        dec = 0.752
        frame_width = '26.48m'
        frame_height = '26.48m'
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, ra, dec, frame_width, frame_height, cat_name="GAIA-DR2", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(expected_numsrcs, num_ref_srcs)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_Sinistro_NH_existing_overlap(self):

        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_0.12+0.75_39.72mx39.72m_2026.5271.cat')
        expected_numsrcs = -1

        self.touch(expected_refcat)
        ra = 0.134
        dec = 0.743
        frame_width = '26.48m'
        frame_height = '26.48m'
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, ra, dec, frame_width, frame_height, cat_name="GAIA-DR2", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(expected_numsrcs, num_ref_srcs)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_positions_propagated_to_epoch(self):

        ra = 122.5
        dec = -57.75
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, ra, dec, '26.5m', '26.5m', cat_name="GAIA-DR2", epoch=self.epoch)

        mock_table, mock_cat_name = mock_get_vizier_catalog_table(ra, dec, '26.5m', '26.5m')
        dt = self.epoch_jyear - 2015.5
        with fits.open(refcat) as hdulist:
            self.assertEqual('LDAC_IMHEAD', hdulist[1].header['EXTNAME'])
            self.assertEqual('obtained through Vizier, positions at epoch 2026.5271', hdulist[1].data['Field Header Card'][0])
            self.assertEqual('LDAC_OBJECTS', hdulist[2].header['EXTNAME'])
            ldac_table = hdulist[2].data
            self.assertEqual(2, len(ldac_table))
            for row, mock_row in zip(ldac_table, mock_table):
                expected_ra = mock_row['RA_ICRS'] + mock_row['pmRA'] * dt / 3.6e6 / cos(radians(mock_row['DE_ICRS']))
                expected_dec = mock_row['DE_ICRS'] + mock_row['pmDE'] * dt / 3.6e6
                self.assertAlmostEqual(expected_ra, row['XWIN_WORLD'], 9)
                self.assertAlmostEqual(expected_dec, row['YWIN_WORLD'], 9)
                self.assertAlmostEqual(self.epoch_jyear, row['OBSDATE'], 7)
                self.assertAlmostEqual(mock_row['Gmag'], row['MAG'], 4)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_epoch_cache_hit_same_night(self):

        # Catalog from 0.001 yr (~9 hours) earlier is close enough
        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_122.50-57.75_39.7500mx39.7500m_2026.5261.cat')
        expected_numsrcs = -1

        self.touch(expected_refcat)
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="GAIA-DR2", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(expected_numsrcs, num_ref_srcs)

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_epoch_cache_miss_other_night(self):

        old_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_122.50-57.75_39.7500mx39.7500m_2026.4000.cat')
        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_122.50-57.75_39.7500mx39.7500m_2026.5271.cat')
        expected_numsrcs = 2

        self.touch(old_refcat)
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="GAIA-DR2", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(expected_numsrcs, num_ref_srcs)
        self.assertTrue(os.path.exists(old_refcat))
        self.assertTrue(os.path.exists(expected_refcat))

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_old_format_cache_ignored(self):

        # Catalogs written before the positions were propagated (no epoch in the name) are not reused
        old_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_122.50-57.75_39.7500mx39.7500m.cat')
        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_122.50-57.75_39.7500mx39.7500m_2026.5271.cat')
        expected_numsrcs = 2

        self.touch(old_refcat)
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="GAIA-DR2", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(expected_numsrcs, num_ref_srcs)
        self.assertTrue(os.path.exists(old_refcat))

    @patch('photometrics.catalog_subs.get_vizier_catalog_table', mock_get_vizier_catalog_table)
    def test_epoch_as_float(self):

        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR2_122.50-57.75_39.7500mx39.7500m_2026.5271.cat')

        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="GAIA-DR2", epoch=self.epoch_jyear)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(2, num_ref_srcs)

    def test_no_epoch_raises(self):

        with self.assertRaises(ValueError):
            get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="GAIA-DR2")

    def test_unsupported_catalog_raises(self):

        with self.assertRaises(ValueError):
            get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="UCAC4", epoch=self.epoch)


    @patch('photometrics.catalog_subs.get_vizier_catalog_table')
    @patch('photometrics.catalog_subs.get_gaia_archive_catalog_table', side_effect=mock_get_vizier_catalog_table)
    def test_GAIA_DR4_from_archive(self, mock_archive, mock_vizier):

        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR4_122.50-57.75_39.7500mx39.7500m_2026.5271.cat')

        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="GAIA-DR4", rmag_limit="<=20.5", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(2, num_ref_srcs)
        self.assertTrue(os.path.exists(expected_refcat))
        mock_archive.assert_called_once_with(122.5, -57.75, '39.7500m', '39.7500m', 'GAIA-DR4', 10000, '<=20.5')
        mock_vizier.assert_not_called()
        with fits.open(refcat) as hdulist:
            self.assertEqual('obtained through the ESA Gaia archive, positions at epoch 2026.5271', hdulist[1].data['Field Header Card'][0])

    @patch('photometrics.catalog_subs.get_gaia_archive_catalog_table', side_effect=mock_get_vizier_catalog_table)
    def test_GAIA_DR4_propagated_from_2017_5(self, mock_archive):

        ra = 122.5
        dec = -57.75
        refcat, _ = get_reference_catalog(self.temp_dir, ra, dec, '26.5m', '26.5m', cat_name="GAIA-DR4", epoch=self.epoch)

        mock_table, _ = mock_get_vizier_catalog_table(ra, dec, '26.5m', '26.5m')
        dt = self.epoch_jyear - 2017.5
        with fits.open(refcat) as hdulist:
            ldac_table = hdulist[2].data
            self.assertEqual(2, len(ldac_table))
            for row, mock_row in zip(ldac_table, mock_table):
                expected_ra = mock_row['RA_ICRS'] + mock_row['pmRA'] * dt / 3.6e6 / cos(radians(mock_row['DE_ICRS']))
                expected_dec = mock_row['DE_ICRS'] + mock_row['pmDE'] * dt / 3.6e6
                self.assertAlmostEqual(expected_ra, row['XWIN_WORLD'], 9)
                self.assertAlmostEqual(expected_dec, row['YWIN_WORLD'], 9)
                self.assertAlmostEqual(self.epoch_jyear, row['OBSDATE'], 7)

    @patch('photometrics.catalog_subs.get_gaia_archive_catalog_table', side_effect=mock_get_vizier_catalog_table)
    def test_GAIA_DR4_ignores_cached_GAIA_DR3(self, mock_archive):

        dr3_refcat = os.path.join(self.temp_dir, 'GAIA-DR3_122.50-57.75_39.7500mx39.7500m_2026.5271.cat')
        expected_refcat = os.path.join(self.temp_dir, 'GAIA-DR4_122.50-57.75_39.7500mx39.7500m_2026.5271.cat')

        self.touch(dr3_refcat)
        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="GAIA-DR4", epoch=self.epoch)

        self.assertEqual(expected_refcat, refcat)
        self.assertEqual(2, num_ref_srcs)
        self.assertEqual(1, mock_archive.call_count)

    @patch('photometrics.catalog_subs.get_gaia_archive_catalog_table')
    def test_GAIA_DR4_no_stars(self, mock_archive):

        mock_table, _ = mock_get_vizier_catalog_table(122.5, -57.75, '26.5m', '26.5m')
        mock_archive.return_value = (mock_table[:0], 'GAIA-DR4')

        refcat, num_ref_srcs = get_reference_catalog(self.temp_dir, 122.5, -57.75, '26.5m', '26.5m', cat_name="GAIA-DR4", epoch=self.epoch)

        self.assertIsNone(refcat)
        self.assertIsNone(num_ref_srcs)
        self.assertEqual([], glob(os.path.join(self.temp_dir, '*')))


class TestExistingCatalogCoverage(TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix='tmp_neox_')

        self.header = { 'ra' : 228.25,
                        'dec': 38.40,
                        'width': '4.5m',
                        'height': '3.0m',
                      }
        self.expected_ref_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_228.25+38.40_6.7500mx4.5000m.cat')

        self.remove = True
        self.debug_print = False

    def tearDown(self):
        if self.remove:
            try:
                files_to_remove = glob(os.path.join(self.temp_dir, '*'))
                for file_to_rm in files_to_remove:
                    os.remove(file_to_rm)
            except OSError:
                print("Error removing files in temporary test directory", self.temp_dir)
            try:
                os.rmdir(self.temp_dir)
                if self.debug_print:
                    print("Removed", self.temp_dir)
            except OSError:
                print("Error removing temporary test directory", self.temp_dir)
        else:
            print("Temporary test directory=", self.temp_dir)

    def touch(self, fname, times=None):
        with open(fname, 'a'):
            os.utime(fname, times)

    def test_empty_dir(self):

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'])

        self.assertEqual(None, existing_catalog)

    def test_not_a_dir(self):

        existing_catalog = existing_catalog_coverage(self.expected_ref_catalog, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'])

        self.assertEqual(None, existing_catalog)

    def test_wrong_cattype(self):
        self.touch(self.expected_ref_catalog)

        ra = self.header['ra'] + 0.25
        dec = self.header['dec'] - 0.01
        existing_catalog = existing_catalog_coverage(self.temp_dir, ra, dec, self.header['width'], self.header['height'], cat_name='PPMXL')

        self.assertEqual(None, existing_catalog)

    def test_1cat(self):
        self.touch(self.expected_ref_catalog)

        ra = self.header['ra'] + 0.0125
        dec = self.header['dec'] - 0.005
        existing_catalog = existing_catalog_coverage(self.temp_dir, ra, dec, self.header['width'], self.header['height'])

        self.assertEqual(self.expected_ref_catalog, existing_catalog)

    def test_1cat_nooverlap(self):
        self.touch(self.expected_ref_catalog)

        ra = self.header['ra'] + 10
        dec = self.header['dec'] - 10
        existing_catalog = existing_catalog_coverage(self.temp_dir, ra, dec, self.header['width'], self.header['height'])

        self.assertEqual(None, existing_catalog)

    def test_2cat_lhs(self):
        self.touch(self.expected_ref_catalog)
        second_cat = os.path.join(self.temp_dir, 'GAIA-DR3_228.14+38.40_6.7500mx4.500m.cat')
        self.touch(second_cat)

        ra = self.header['ra'] + 0.01
        dec = self.header['dec'] - 0.01
        existing_catalog = existing_catalog_coverage(self.temp_dir, ra, dec, self.header['width'], self.header['height'])

        self.assertEqual(self.expected_ref_catalog, existing_catalog)

    def test_2cat_rhs(self):
        self.touch(self.expected_ref_catalog)
        second_cat = os.path.join(self.temp_dir, 'GAIA-DR3_228.14+38.40_6.7500mx4.500m.cat')
        self.touch(second_cat)

        ra = self.header['ra'] - 0.10
        dec = self.header['dec'] + 0.01
        existing_catalog = existing_catalog_coverage(self.temp_dir, ra, dec, self.header['width'], self.header['height'])

        self.assertEqual(second_cat, existing_catalog)

    def test_1cat_SH(self):
        ref_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_120.55-59.00_40.000mx40.000m.cat')

        self.touch(ref_catalog)

        ra = 120.58
        dec = -59.01
        width = '26.4m'
        height = '26.4m'
        existing_catalog = existing_catalog_coverage(self.temp_dir, ra, dec, width, height)

        self.assertEqual(ref_catalog, existing_catalog)

    def test_epoch_hit(self):
        ref_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_228.25+38.40_6.7500mx4.5000m_2026.5250.cat')
        self.touch(ref_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], epoch=2026.52)

        self.assertEqual(ref_catalog, existing_catalog)

    def test_epoch_miss(self):
        ref_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_228.25+38.40_6.7500mx4.5000m_2026.4000.cat')
        self.touch(ref_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], epoch=2026.52)

        self.assertIsNone(existing_catalog)

    def test_epoch_tolerance(self):
        ref_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_228.25+38.40_6.7500mx4.5000m_2026.5000.cat')
        self.touch(ref_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], epoch=2026.52, epoch_tolerance=0.05)
        self.assertEqual(ref_catalog, existing_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], epoch=2026.52, epoch_tolerance=0.01)
        self.assertIsNone(existing_catalog)

    def test_epoch_ignores_old_format(self):
        self.touch(self.expected_ref_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], epoch=2026.52)

        self.assertIsNone(existing_catalog)

    def test_no_epoch_ignores_new_format(self):
        ref_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_228.25+38.40_6.7500mx4.5000m_2026.5250.cat')
        self.touch(ref_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'])

        self.assertIsNone(existing_catalog)

    def test_mixed_formats(self):
        new_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_228.25+38.40_6.7500mx4.5000m_2026.5250.cat')
        self.touch(self.expected_ref_catalog)
        self.touch(new_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'])
        self.assertEqual(self.expected_ref_catalog, existing_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], epoch=2026.52)
        self.assertEqual(new_catalog, existing_catalog)

    def test_dr3_ignores_dr4(self):
        dr4_catalog = os.path.join(self.temp_dir, 'GAIA-DR4_228.25+38.40_6.7500mx4.5000m_2026.5250.cat')
        self.touch(dr4_catalog)

        existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], cat_name='GAIA-DR3', epoch=2026.52)

        self.assertIsNone(existing_catalog)

    def test_dr3_and_dr4_kept_apart(self):
        dr3_catalog = os.path.join(self.temp_dir, 'GAIA-DR3_228.25+38.40_6.7500mx4.5000m_2026.5250.cat')
        dr4_catalog = os.path.join(self.temp_dir, 'GAIA-DR4_228.25+38.40_6.7500mx4.5000m_2026.5250.cat')
        self.touch(dr3_catalog)
        self.touch(dr4_catalog)

        for cat_name, expected_catalog in [('GAIA-DR3', dr3_catalog), ('GAIA-DR4', dr4_catalog)]:
            existing_catalog = existing_catalog_coverage(self.temp_dir, self.header['ra'], self.header['dec'], self.header['width'], self.header['height'], cat_name=cat_name, epoch=2026.52)
            self.assertEqual(expected_catalog, existing_catalog, msg=cat_name)


class TestConvertCatfileToCorners(TestCase):

    def test_nopath1(self):
        expected_tl = (228.5, 38.65)
        expected_br = (228.0, 38.15)

        cat_file = 'GAIA-DR3_228.25+38.40_30.0000mx30.0000m.cat'

        top_left, bottom_right = convert_catfile_to_corners(cat_file)

        self.assertEqual(expected_tl, top_left)
        self.assertEqual(expected_br, bottom_right)

    def test_nopath2(self):
        expected_tl = (28.5, -38.15)
        expected_br = (28.0, -38.65)

        cat_file = 'GAIA-DR3_28.25-38.40_30.0000mx30.0000m.cat'

        top_left, bottom_right = convert_catfile_to_corners(cat_file)

        self.assertEqual(expected_tl, top_left)
        self.assertEqual(expected_br, bottom_right)

    def test_nopath3(self):
        expected_tl = (328.503525, -38.229465)
        expected_br = (327.996475, -38.570535)

        cat_file = 'GAIA-DR3_328.25-38.40_30.4230mx20.4642m.cat'

        top_left, bottom_right = convert_catfile_to_corners(cat_file)

        self.assertEqual(expected_tl, top_left)
        self.assertEqual(expected_br, bottom_right)

    def test_nopath_epoch(self):
        expected_tl = (328.503525, -38.229465)
        expected_br = (327.996475, -38.570535)

        cat_file = 'GAIA-DR3_328.25-38.40_30.4230mx20.4642m_2026.5271.cat'

        top_left, bottom_right = convert_catfile_to_corners(cat_file)

        self.assertEqual(expected_tl, top_left)
        self.assertEqual(expected_br, bottom_right)

    def test_withpath1(self):
        expected_tl = (228.5, 38.65)
        expected_br = (228.0, 38.15)

        cat_file = os.path.join('/tmp', 'tmp_neox_cucumber', 'GAIA-DR3_228.25+38.40_30.0000mx30.0000m.cat')

        top_left, bottom_right = convert_catfile_to_corners(cat_file)

        self.assertEqual(expected_tl, top_left)
        self.assertEqual(expected_br, bottom_right)

    def test_withpath2(self):
        expected_tl = (120.8, -58.75)
        expected_br = (120.3, -59.25)

        cat_file = os.path.join('/tmp', 'tmp_neox_cucumber', 'GAIA-DR3_120.55-59.00_30.0000mx30.0000m.cat')

        top_left, bottom_right = convert_catfile_to_corners(cat_file)

        self.assertEqual(expected_tl, top_left)
        self.assertEqual(expected_br, bottom_right)

    def test_withpath3(self):
        expected_tl = None
        expected_br = None

        cat_file = os.path.join('/tmp', 'tmp_neox_cucumber', 'GAIA-DR3.cat')

        top_left, bottom_right = convert_catfile_to_corners(cat_file)

        self.assertEqual(expected_tl, top_left)
        self.assertEqual(expected_br, bottom_right)


class TestParseCatfileName(SimpleTestCase):

    def test_with_epoch(self):
        expected_parts = { 'cat_name' : 'GAIA-DR3', 'ra' : 228.33, 'dec' : 38.4,
                           'width' : '6.7500m', 'height' : '4.5000m', 'epoch' : 2026.5271 }

        name_parts = parse_catfile_name('GAIA-DR3_228.33+38.40_6.7500mx4.5000m_2026.5271.cat')

        self.assertEqual(expected_parts, name_parts)

    def test_gaia_dr4(self):
        expected_parts = { 'cat_name' : 'GAIA-DR4', 'ra' : 122.5, 'dec' : -57.75,
                           'width' : '39.7500m', 'height' : '39.7500m', 'epoch' : 2026.5271 }

        name_parts = parse_catfile_name('GAIA-DR4_122.50-57.75_39.7500mx39.7500m_2026.5271.cat')

        self.assertEqual(expected_parts, name_parts)
        self.assertEqual(2026.5271, refcat_epoch_from_name('GAIA-DR4_122.50-57.75_39.7500mx39.7500m_2026.5271.cat'))

    def test_without_epoch(self):
        expected_parts = { 'cat_name' : 'GAIA-DR2', 'ra' : 0.12, 'dec' : 0.75,
                           'width' : '39.72m', 'height' : '39.72m', 'epoch' : None }

        name_parts = parse_catfile_name('GAIA-DR2_0.12+0.75_39.72mx39.72m.cat')

        self.assertEqual(expected_parts, name_parts)

    def test_with_path(self):
        expected_parts = { 'cat_name' : 'GAIA-DR3', 'ra' : 120.55, 'dec' : -59.0,
                           'width' : '30.0000m', 'height' : '30.0000m', 'epoch' : 2026.5271 }

        name_parts = parse_catfile_name(os.path.join('/tmp', 'tmp_neox_1.23+4.56', 'GAIA-DR3_120.55-59.00_30.0000mx30.0000m_2026.5271.cat'))

        self.assertEqual(expected_parts, name_parts)

    def test_other_type(self):
        expected_parts = { 'cat_name' : 'GAIA-DR3', 'ra' : 228.33, 'dec' : 38.4,
                           'width' : '6.7500m', 'height' : '4.5000m', 'epoch' : None }

        name_parts = parse_catfile_name('GAIA-DR3_228.33+38.40_6.7500mx4.5000m.db', '*.db')

        self.assertEqual(expected_parts, name_parts)

    def test_no_match(self):
        self.assertIsNone(parse_catfile_name('GAIA-DR2.cat'))
        self.assertIsNone(parse_catfile_name('GAIA-DR3_228.33+38.40_6.7500mx4.5000m.db'))

    def test_epoch_from_name(self):
        self.assertEqual(2026.5271, refcat_epoch_from_name('GAIA-DR3_228.33+38.40_6.7500mx4.5000m_2026.5271.cat'))
        self.assertIsNone(refcat_epoch_from_name('GAIA-DR3_228.33+38.40_6.7500mx4.5000m.cat'))
        self.assertIsNone(refcat_epoch_from_name('GAIA-DR2.cat'))


class TestPropagateGaiaPositions(SimpleTestCase):

    def make_table(self, rows):
        names = ('RA_ICRS', 'DE_ICRS', 'e_RA_ICRS', 'e_DE_ICRS', 'pmRA', 'pmDE', 'e_pmRA', 'e_pmDE', 'Gmag', 'e_Gmag')
        units = (u.deg, u.deg, u.mas, u.mas, u.mas / u.yr, u.mas / u.yr, u.mas / u.yr, u.mas / u.yr, u.mag, u.mag)
        table = Table(rows=rows, names=names, dtype=['<f8'] * len(names))
        for name, unit in zip(names, units):
            table[name].unit = unit
        return table

    def test_known_shift(self):
        # 360 mas/yr for 10 years = 3600 mas = 0.001 deg; RA shift is divided by cos(60) = 0.5
        table = self.make_table([(100.0, 60.0, 1.0, 1.0, 360.0, -360.0, 0.3, 0.4, 15.5, 0.01)])

        new_table = propagate_gaia_positions(table, 2026.0, 2016.0)

        self.assertEqual(['ra', 'dec', 'e_ra', 'e_dec', 'mag', 'e_mag'], new_table.colnames)
        self.assertEqual(1, len(new_table))
        self.assertAlmostEqual(100.002, new_table['ra'][0], 10)
        self.assertAlmostEqual(59.999, new_table['dec'][0], 10)
        self.assertAlmostEqual(sqrt(1.0**2 + 3.0**2) / 3.6e6, new_table['e_ra'][0], 15)
        self.assertAlmostEqual(sqrt(1.0**2 + 4.0**2) / 3.6e6, new_table['e_dec'][0], 15)
        self.assertEqual(15.5, new_table['mag'][0])
        self.assertEqual(0.01, new_table['e_mag'][0])
        self.assertEqual(u.deg, new_table['ra'].unit)
        self.assertEqual(u.deg, new_table['e_dec'].unit)

    def test_zero_interval(self):
        table = self.make_table([(100.0, 60.0, 1.0, 2.0, 360.0, -360.0, 0.3, 0.4, 15.5, 0.01)])

        new_table = propagate_gaia_positions(table, 2016.0, 2016.0)

        self.assertEqual(100.0, new_table['ra'][0])
        self.assertEqual(60.0, new_table['dec'][0])
        self.assertAlmostEqual(1.0 / 3.6e6, new_table['e_ra'][0], 15)
        self.assertAlmostEqual(2.0 / 3.6e6, new_table['e_dec'][0], 15)

    def test_missing_proper_motion(self):
        table = self.make_table([(100.0, 60.0, 1.0, 1.0, 360.0, -360.0, 0.3, 0.4, 15.5, 0.01),
                                 (101.0, 61.0, 1.0, 1.0,   0.0,    0.0, 0.0, 0.0, 16.5, 0.02)])
        table['pmRA'] = MaskedColumn(table['pmRA'], mask=[False, True])
        table['pmDE'] = MaskedColumn(table['pmDE'], mask=[False, True])
        table['e_pmRA'] = MaskedColumn(table['e_pmRA'], mask=[False, True])
        table['e_pmDE'] = MaskedColumn(table['e_pmDE'], mask=[False, True])

        new_table = propagate_gaia_positions(table, 2026.0, 2016.0)

        self.assertEqual(2, len(new_table))
        self.assertAlmostEqual(100.002, new_table['ra'][0], 10)
        self.assertEqual(101.0, new_table['ra'][1])
        self.assertEqual(61.0, new_table['dec'][1])
        # 10 mas/yr floor for 10 years = 100 mas
        self.assertAlmostEqual(sqrt(1.0**2 + 100.0**2) / 3.6e6, new_table['e_ra'][1], 15)
        self.assertAlmostEqual(sqrt(1.0**2 + 100.0**2) / 3.6e6, new_table['e_dec'][1], 15)

    def test_ra_wrap(self):
        # 3600 mas/yr for 1 year at the equator = 0.001 deg across RA=360
        table = self.make_table([(359.9995, 0.0, 1.0, 1.0, 3600.0, 0.0, 0.1, 0.1, 15.5, 0.01)])

        new_table = propagate_gaia_positions(table, 2017.0, 2016.0)

        self.assertAlmostEqual(0.0005, new_table['ra'][0], 10)

    def test_errors_in_arcsec_converted(self):
        table = self.make_table([(100.0, 0.0, 0.001, 0.002, 0.0, 0.0, 0.0, 0.0, 15.5, 0.01)])
        table['e_RA_ICRS'].unit = u.arcsec
        table['e_DE_ICRS'].unit = u.arcsec

        new_table = propagate_gaia_positions(table, 2016.0, 2016.0)

        self.assertAlmostEqual(1.0 / 3.6e6, new_table['e_ra'][0], 15)
        self.assertAlmostEqual(2.0 / 3.6e6, new_table['e_dec'][0], 15)

    def test_matches_astropy(self):
        # Compare the linear propagation with the rigorous (ERFA pmsafe) one over 10.5 years: a typical
        # field star (row 3) agrees to < 1 microarcsec, a 500 mas/yr high proper motion star at dec=+60
        # (row 1) to 0.13 mas from the second order terms
        import warnings
        from astropy.coordinates import SkyCoord
        from erfa import ErfaWarning
        table = self.make_table([(100.0, 60.0, 1.0, 1.0, 360.0, -360.0, 0.3, 0.4, 15.5, 0.01),
                                 (250.0, -45.0, 1.0, 1.0, -120.0, 80.0, 0.3, 0.4, 15.5, 0.01),
                                 (240.24, -22.24, 1.0, 1.0, -5.0, 8.0, 0.3, 0.4, 15.5, 0.01)])

        new_table = propagate_gaia_positions(table, 2026.5, 2016.0)

        start = SkyCoord(ra=table['RA_ICRS'], dec=table['DE_ICRS'], pm_ra_cosdec=table['pmRA'], pm_dec=table['pmDE'],
                         obstime=Time(2016.0, format='jyear', scale='tt'), frame='icrs')
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', ErfaWarning)
            expected = start.apply_space_motion(new_obstime=Time(2026.5, format='jyear', scale='tt'))
        new_coords = SkyCoord(ra=new_table['ra'], dec=new_table['dec'], frame='icrs')
        separations = expected.separation(new_coords).to(u.mas).value
        self.assertTrue((separations < 0.2).all(), separations)
        self.assertLess(separations[2], 0.001)


class TestWriteLDAC(SimpleTestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.table = Table([[100.002, 250.0], [59.999, -45.0], [1.0e-6, 2.0e-6], [1.5e-6, 2.5e-6], [15.5, 16.5], [0.01, 0.02]],
                           names=('ra', 'dec', 'e_ra', 'e_dec', 'mag', 'e_mag'),
                           units=(u.deg, u.deg, u.deg, u.deg, u.mag, u.mag))

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_columns_and_epoch(self):
        output_file = os.path.join(self.temp_dir, 'GAIA-DR3_test.cat')

        num_sources = write_ldac(self.table, output_file, 2026.5271)

        self.assertEqual(2, num_sources)
        with fits.open(output_file) as hdulist:
            self.assertEqual(3, len(hdulist))
            self.assertEqual('LDAC_IMHEAD', hdulist[1].header['EXTNAME'])
            self.assertEqual('obtained through Vizier, positions at epoch 2026.5271', hdulist[1].data['Field Header Card'][0])
            self.assertEqual('LDAC_OBJECTS', hdulist[2].header['EXTNAME'])
            self.assertEqual(['XWIN_WORLD', 'YWIN_WORLD', 'ERRAWIN_WORLD', 'ERRBWIN_WORLD', 'MAG', 'MAGERR', 'OBSDATE'],
                             hdulist[2].columns.names)
            self.assertEqual('deg', hdulist[2].columns['XWIN_WORLD'].unit)
            self.assertEqual('yr', hdulist[2].columns['OBSDATE'].unit)
            data = hdulist[2].data
            assert_allclose([100.002, 250.0], data['XWIN_WORLD'])
            assert_allclose([59.999, -45.0], data['YWIN_WORLD'])
            assert_allclose([1.0e-6, 2.0e-6], data['ERRAWIN_WORLD'], rtol=1e-6)
            assert_allclose([15.5, 16.5], data['MAG'])
            assert_allclose([2026.5271, 2026.5271], data['OBSDATE'])


    def test_source(self):
        output_file = os.path.join(self.temp_dir, 'GAIA-DR4_test.cat')

        num_sources = write_ldac(self.table, output_file, 2026.5271, source='the ESA Gaia archive')

        self.assertEqual(2, num_sources)
        with fits.open(output_file) as hdulist:
            self.assertEqual('obtained through the ESA Gaia archive, positions at epoch 2026.5271', hdulist[1].data['Field Header Card'][0])


class TestReferenceCatalogService(SimpleTestCase):

    def test_esa_gaia_archive(self):
        self.assertEqual(('ESA', 'the ESA Gaia archive'), reference_catalog_service('GAIA-DR4'))

    def test_vizier(self):
        for cat_name in ('GAIA-DR3', 'GAIA-EDR3', 'GAIA-DR2', 'UCAC4', 'PPMXL'):
            self.assertEqual(('CDS', 'Vizier'), reference_catalog_service(cat_name), msg=cat_name)


class FITSUnitTest(TestCase):
    def __init__(self, *args, **kwargs):
        super(FITSUnitTest, self).__init__(*args, **kwargs)

    def setUp(self):
        # Read in example FITS source catalog
        self.test_filename = os.path.join('photometrics', 'tests', 'oracdr_test_catalog.fits')
        hdulist = fits.open(self.test_filename)
        self.test_header = hdulist[0].header
        self.test_table = hdulist[1].data
        hdulist.close()
        self.table_firstitem = self.test_table[0:1]
        self.table_lastitem = self.test_table[-1:]
        self.table_item_flags24 = self.test_table[2:3]
        self.table_num_flags0 = len(where(self.test_table['flags'] == 0)[0])

        self.test_bad_ldacfilename = os.path.join('photometrics', 'tests', 'ldac_test_catalog_corrupt.fits')
        self.test_ldacfilename = os.path.join('photometrics', 'tests', 'ldac_test_catalog.fits')
        hdulist = fits.open(self.test_ldacfilename)
        header_array = hdulist[1].data[0][0]
        header = fits_ldac_to_header(header_array)
        self.test_ldacwcs = WCS(header)
        self.test_ldac_pixscale = round(proj_plane_pixel_scales(self.test_ldacwcs).mean()*3600.0, 5)
        self.test_ldactable = hdulist[2].data
        hdulist.close()
        self.ldac_table_firstitem = self.test_ldactable[0:1]

        self.test_photpipefilename = os.path.join('photometrics', 'tests', 'photpipe_test_ldac.fits')
        hdulist = fits.open(self.test_photpipefilename)
        # FITS header in the example above is broken (as it is from photometrypipeline)
        # so need to read a fixed version to make the WCS from
        header = fits.Header.fromtextfile(os.path.join('photometrics', 'tests', 'example_photpipe.head'))
        self.test_photpipe_ldacwcs = WCS(header)
        self.test_photpipe_ldac_pixscale = round(proj_plane_pixel_scales(self.test_photpipe_ldacwcs).mean()*3600.0, 5)
        self.test_photpipe_ldactable = hdulist[2].data
        hdulist.close()
        self.photpipe_table_firstitem = self.test_photpipe_ldactable[0:1]

        self.test_banzaifilename = os.path.join('photometrics', 'tests', 'banzai_test_frame.fits.fz')
        hdulist = fits.open(self.test_banzaifilename)
        self.test_banzaiheader = hdulist['SCI'].header
        self.test_banzaitable = hdulist['CAT'].data
        self.test_banzaiwcs = WCS(self.test_banzaiheader)
        hdulist.close()
        self.banzai_table_firstitem = self.test_banzaitable[0:1]

        self.test_uncomp_banzaifilename = os.path.join('photometrics', 'tests', 'banzai_test_frame.fits')
        hdulist = fits.open(self.test_uncomp_banzaifilename)
        self.test_uncomp_banzaiheader = hdulist['SCI'].header
        self.test_uncomp_banzaitable = hdulist['CAT'].data
        hdulist.close()
        self.uncomp_banzai_table_firstitem = self.test_banzaitable[0:1]

        self.test_swopefilename = os.path.join('photometrics', 'tests', 'swope_test_frame.fits')
        hdulist = fits.open(self.test_swopefilename)
        self.test_swopeheader = hdulist[0].header
        self.test_swope_wcs = WCS(self.test_swopeheader)
        hdulist.close()

        self.test_swopeldacfilename = os.path.join('photometrics', 'tests', 'swope_test_ldac.fits')
        hdulist = fits.open(self.test_swopeldacfilename)
        header_array = hdulist[1].data[0][0]
        header = fits_ldac_to_header(header_array)
        self.test_swope_ldacwcs = WCS(header)
        self.test_swope_ldac_pixscale = round(proj_plane_pixel_scales(self.test_swope_ldacwcs).mean()*3600.0, 5)
        self.test_swope_ldactable = hdulist[2].data
        hdulist.close()
        self.swope_table_firstitem = self.test_swope_ldactable[0:1]

        self.test_mrofilename = os.path.join('photometrics', 'tests', 'mro_test_frame.fits')
        hdulist = fits.open(self.test_mrofilename)
        self.test_mroheader = hdulist[0].header
        hdulist.close()

        self.test_mroldacfilename = os.path.join('photometrics', 'tests', 'mro_test_ldac.fits')
        hdulist = fits.open(self.test_mroldacfilename)
        header_array = hdulist[1].data[0][0]
        header = fits_ldac_to_header(header_array)
        self.test_mro_ldacwcs = WCS(header)
        self.test_mro_ldac_pixscale = round(proj_plane_pixel_scales(self.test_mro_ldacwcs).mean()*3600.0, 5)
        self.test_mro_ldactable = hdulist[2].data
        hdulist.close()
        self.mro_table_firstitem = self.test_mro_ldactable[0:1]

        self.test_hotpantsfilename = os.path.join('photometrics', 'tests', 'hotpants_test_frame.fits')
        hdulist = fits.open(self.test_hotpantsfilename)
        self.test_hotpantsheader = hdulist[0].header
        self.test_hotpants_wcs = WCS(self.test_hotpantsheader)
        self.test_hotpants_convkernel_table = hdulist[1].data
        hdulist.close()

        column_types = [('ccd_x', '>f4'), 
                        ('ccd_y', '>f4'), 
                        ('obs_ra', '>f8'), 
                        ('obs_dec', '>f8'), 
                        ('obs_ra_err', '>f8'), 
                        ('obs_dec_err', '>f8'), 
                        ('major_axis', '>f4'), 
                        ('minor_axis', '>f4'), 
                        ('ccd_pa', '>f4'), 
                        ('obs_mag', '>f4'), 
                        ('obs_mag_err', '>f4'), 
                        ('obs_sky_bkgd', '>f4'), 
                        ('flags', '>i2'),
                        ('flux_max', '>f4'),
                        ('threshold', '>f4')
                       ]
        self.basic_table = Table(dtype=column_types)

        self.maxDiff = None
        self.precision = 7
        self.rtol = 10**-self.precision

        self.flux2mag = 2.5/log(10)

    def compare_tables(self, expected_catalog, catalog, precision=4):
        for column in expected_catalog.colnames:
            expected_column_value = expected_catalog[column].quantity
            catalog_column_value = catalog[column].quantity
            assert_quantity_allclose(expected_column_value, catalog_column_value, precision)

    def compare_headers(self, expected_params, frame_header, rtol=1e-8):
        self.assertEqual(len(expected_params), len(frame_header))
        for key in expected_params:
            err_msg = 'Failure on key='+key
            if key != 'wcs':
                if type(expected_params[key]) == float:
                    assert_allclose(expected_params[key], frame_header[key],rtol=1e-5, err_msg=err_msg)
                else:
                    self.assertEqual(expected_params[key], frame_header[key], msg=err_msg)
            else:
                expected_wcs = expected_params[key].wcs
                frame_wcs = frame_header[key].wcs
                assert_allclose(expected_wcs.crval, frame_wcs.crval, rtol=rtol, err_msg=err_msg)
                assert_allclose(expected_wcs.crpix, frame_wcs.crpix, rtol=rtol, err_msg=err_msg)
                if hasattr(frame_wcs, 'cd'):
                    assert_allclose(expected_wcs.cd, frame_wcs.cd, rtol=rtol, err_msg=err_msg)
                elif hasattr(frame_wcs, 'pc'):
                    assert_allclose(expected_wcs.pc, frame_wcs.pc, rtol=rtol, err_msg=err_msg)
                else:
                    pass


class TestOpenFITSCatalog(FITSUnitTest):

    def test_catalog_does_not_exist(self):
        expected_hdr = {}
        expected_tbl = {}
        expected_cattype = None

        hdr, tbl, cattype = open_fits_catalog('wibble')

        self.assertEqual(expected_hdr, hdr)
        self.assertEqual(expected_tbl, tbl)
        self.assertEqual(expected_cattype, cattype)

    def test_catalog_is_not_FITS(self):
        expected_hdr = {}
        expected_tbl = {}
        expected_cattype = None

        hdr, tbl, cattype = open_fits_catalog(os.path.join('photometrics', 'tests', '__init__.py'))

        self.assertEqual(expected_hdr, hdr)
        self.assertEqual(expected_tbl, tbl)
        self.assertEqual(expected_cattype, cattype)

    def test_catalog_read_length(self):
        expected_hdr_len = len(self.test_header)
        expected_tbl_len = len(self.test_table)
        expected_cattype = 'LCOGT'

        hdr, tbl, cattype = open_fits_catalog(self.test_filename)

        self.assertEqual(expected_hdr_len, len(hdr))
        self.assertEqual(expected_tbl_len, len(tbl))
        self.assertEqual(expected_cattype, cattype)

    def test_catalog_read_hdr_keyword(self):
        expected_hdr_value = self.test_header['INSTRUME']

        hdr, tbl, cattype = open_fits_catalog(self.test_filename)

        self.assertEqual(expected_hdr_value, hdr['INSTRUME'])

    def test_catalog_read_tbl_column(self):
        expected_tbl_value = 'X_IMAGE'
        expected_tbl_units = 'pixel'

        hdr, tbl, cattype = open_fits_catalog(self.test_filename)

        self.assertEqual(expected_tbl_value, tbl.columns[1].name)
        self.assertEqual(expected_tbl_units, tbl.columns[1].unit)

    def test_catalog_read_xy(self):
        # X,Y CCD Co-ordinates of the last detection
        expected_x = 1067.9471
        expected_y = 1973.7445

        hdr, tbl, cattype = open_fits_catalog(self.test_filename)

        self.assertAlmostEqual(expected_x, tbl[-1]['X_IMAGE'], 4)
        self.assertAlmostEqual(expected_y, tbl[-1]['Y_IMAGE'], 4)

    def test_ldac_read_catalog(self):
        unexpected_value = {}

        hdr, tbl, cattype = open_fits_catalog(self.test_ldacfilename)
        self.assertNotEqual(len(unexpected_value), len(hdr))
        self.assertNotEqual(len(unexpected_value), len(tbl))
        self.assertNotEqual(unexpected_value, cattype)

    def test_ldac_catalog_read_length(self):
        expected_hdr_len = 352
        expected_tbl_len = len(self.test_ldactable)
        expected_cattype = 'FITS_LDAC'

        hdr, tbl, cattype = open_fits_catalog(self.test_ldacfilename)

        self.assertEqual(expected_hdr_len, len(hdr))
        self.assertEqual(expected_tbl_len, len(tbl))
        self.assertEqual(expected_cattype, cattype)

    def test_ldac_catalog_header(self):
        outpath = os.path.join("photometrics", "tests")
        expected_header = fits.Header.fromfile(os.path.join(outpath, "test_header"), sep='\n', endcard=False, padding=False)

        hdr, tbl, cattype = open_fits_catalog(self.test_ldacfilename)

        for key in expected_header:
            self.assertEqual(expected_header[key], hdr[key],
                msg="Failure on %s (%s != %s)" % (key, expected_header[key], hdr[key]))

    def test_ldac_catalog_read_hdr_keyword(self):
        expected_hdr_value = 'kb76'

        hdr, tbl, cattype = open_fits_catalog(self.test_ldacfilename)

        self.assertEqual(expected_hdr_value, hdr['INSTRUME'])

    def test_catalog_read_tbl_column2(self):
        expected_tbl_value = 'XWIN_IMAGE'
        expected_tbl_units = 'pixel'

        hdr, tbl, cattype = open_fits_catalog(self.test_ldacfilename)

        self.assertEqual(expected_tbl_value, tbl.columns[1].name)
        self.assertEqual(expected_tbl_units, tbl.columns[1].unit)

    def test_ldac_catalog_read_xy(self):
        # X,Y CCD Co-ordinates of the last detection
        expected_x = 1758.0389801526617
        expected_y = 2024.9652134253395

        hdr, tbl, cattype = open_fits_catalog(self.test_ldacfilename)

        self.assertAlmostEqual(expected_x, tbl[-1]['XWIN_IMAGE'], self.precision)
        self.assertAlmostEqual(expected_y, tbl[-1]['YWIN_IMAGE'], self.precision)

    def test_ldac_catalog_bad(self):
        expected_value = {}
        expected_cattype = 'CORRUPT'

        try:
            hdr, tbl, cattype = open_fits_catalog(self.test_bad_ldacfilename)
        except OSError:
            self.fail("open_fits_catalog raised OSError unexpectedly")
        self.assertEqual(expected_value, hdr)
        self.assertEqual(expected_value, tbl)
        self.assertEqual(expected_cattype, cattype)

    def test_banzai_read_catalog(self):
        unexpected_value = {}

        hdr, tbl, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertNotEqual(len(unexpected_value), len(hdr))
        self.assertNotEqual(len(unexpected_value), len(tbl))
        self.assertNotEqual(unexpected_value, cattype)

    def test_banzai_catalog_read_length(self):
        expected_hdr_len = 278-26  # Total-compression keywords
        expected_tbl_len = len(self.test_banzaitable)
        expected_cattype = 'BANZAI'

        hdr, tbl, cattype = open_fits_catalog(self.test_banzaifilename)

        self.assertEqual(expected_hdr_len, len(hdr))
        self.assertEqual(expected_tbl_len, len(tbl))
        self.assertEqual(expected_cattype, cattype)

    def test_banzai_catalog_read_hdr_keyword(self):
        expected_hdr_value = 'kb76'

        hdr, tbl, cattype = open_fits_catalog(self.test_banzaifilename)

        self.assertEqual(expected_hdr_value, hdr['INSTRUME'])

    def test_catalog_read_tbl_column3(self):
        expected_tbl_value = 'XWIN'
#        expected_tbl_units = 'pixel'   # No units in the new table (yet?)

        hdr, tbl, cattype = open_fits_catalog(self.test_banzaifilename)

        self.assertEqual(expected_tbl_value, tbl.columns[2].name)
#        self.assertEqual(expected_tbl_units, tbl.columns[2].unit)

    def test_banzai_catalog_read_xy(self):
        # X,Y CCD Co-ordinates of the last detection
        expected_x = 1990.0072393055439
        expected_y = 1219.86182435688

        hdr, tbl, cattype = open_fits_catalog(self.test_banzaifilename)

        self.assertAlmostEqual(expected_x, tbl[-1]['XWIN'], self.precision)
        self.assertAlmostEqual(expected_y, tbl[-1]['YWIN'], self.precision)

    def test_banzai_catalog_no_cat_HDU(self):
        # Copy file, funpack, remove CAT HDU
        test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        shutil.copy(self.test_banzaifilename, test_dir)
        test_banzaifilename = os.path.join(test_dir, os.path.basename(self.test_banzaifilename))
        status = funpack_fits_file(test_banzaifilename, all_hdus=True)
        self.assertEqual(0, status)
        test_banzaifilename = test_banzaifilename.replace('.fz', '')
        hdulist = fits.open(test_banzaifilename)
        del(hdulist['CAT'])
        errdata = np.zeros((hdulist[0].data.shape), dtype=np.float32)
        hdulist.append(fits.ImageHDU(errdata, name='ERR'))
        hdulist.writeto(test_banzaifilename, overwrite=True, checksum=True)

        expected_hdr_len = 278-22  # Total-compression keywords
        expected_tbl_len = {}
        expected_cattype = 'BANZAI'

        hdr, tbl, cattype = open_fits_catalog(test_banzaifilename)

        self.assertEqual(expected_hdr_len, len(hdr))
        self.assertEqual(expected_tbl_len, tbl)
        self.assertEqual(expected_cattype, cattype)

        shutil.rmtree(test_dir)

    def test_uncomp_banzai_read_catalog(self):
        unexpected_value = {}

        hdr, tbl, cattype = open_fits_catalog(self.test_uncomp_banzaifilename)
        self.assertNotEqual(len(unexpected_value), len(hdr))
        self.assertNotEqual(len(unexpected_value), len(tbl))
        self.assertNotEqual(unexpected_value, cattype)

    def test_uncomp_banzai_catalog_read_length(self):
        expected_hdr_len = 251
        expected_tbl_len = len(self.test_uncomp_banzaitable)
        expected_cattype = 'BANZAI'

        hdr, tbl, cattype = open_fits_catalog(self.test_uncomp_banzaifilename)

        self.assertEqual(expected_hdr_len, len(hdr))
        self.assertEqual(expected_tbl_len, len(tbl))
        self.assertEqual(expected_cattype, cattype)

    def test_uncomp_banzai_catalog_read_hdr_keyword(self):
        expected_hdr_value = 'kb76'

        hdr, tbl, cattype = open_fits_catalog(self.test_uncomp_banzaifilename)

        self.assertEqual(expected_hdr_value, hdr['INSTRUME'])

    def test_uncomp_banzai_catalog_read_tbl_column(self):
        expected_tbl_value = 'XWIN'
#        expected_tbl_units = 'pixel'   # No units in the new table (yet?)

        hdr, tbl, cattype = open_fits_catalog(self.test_uncomp_banzaifilename)

        self.assertEqual(expected_tbl_value, tbl.columns[2].name)
#        self.assertEqual(expected_tbl_units, tbl.columns[2].unit)

    def test_uncomp_banzai_catalog_read_xy(self):
        # X,Y CCD Co-ordinates of the last detection
        expected_x = 1990.0072393055439
        expected_y = 1219.86182435688

        hdr, tbl, cattype = open_fits_catalog(self.test_uncomp_banzaifilename)

        self.assertAlmostEqual(expected_x, tbl[-1]['XWIN'], self.precision)
        self.assertAlmostEqual(expected_y, tbl[-1]['YWIN'], self.precision)

    def test_photpipe_read_catalog(self):
        unexpected_value = {}

        hdr, tbl, cattype = open_fits_catalog(self.test_photpipefilename)
        self.assertNotEqual(len(unexpected_value), len(hdr))
        self.assertNotEqual(len(unexpected_value), len(tbl))
        self.assertNotEqual(unexpected_value, cattype)

    def test_photpipe_catalog_read_length(self):
        expected_hdr_len = 352
        expected_tbl_len = len(self.test_photpipe_ldactable)
        expected_cattype = 'PHOTPIPE_LDAC'

        hdr, tbl, cattype = open_fits_catalog(self.test_photpipefilename)

        self.assertEqual(expected_hdr_len, len(hdr))
        self.assertEqual(expected_tbl_len, len(tbl))
        self.assertEqual(expected_cattype, cattype)

    def test_photpipe_catalog_read_hdr_keyword(self):
        expected_hdr_value = 'fa15'
        expected_hdr_value2 = '0.0003023852695117'


        hdr, tbl, cattype = open_fits_catalog(self.test_photpipefilename)

        self.assertEqual(expected_hdr_value, hdr['INSTRUME'])
        self.assertEqual(str, type(hdr['PV2_10']))
        self.assertEqual(expected_hdr_value2, hdr['PV2_10'])

    def test_swope_header(self):
        outpath = os.path.join("photometrics", "tests")
        expected_header = fits.Header.fromfile(os.path.join(outpath, "swope_test_header"), sep='\n', endcard=False, padding=False)
        expected_tbl = {}
        expected_cattype = 'SWOPE'

        hdr, tbl, cattype = open_fits_catalog(self.test_swopefilename)

        self.assertEqual(expected_cattype, cattype)
        self.assertEqual(expected_tbl, tbl)
        for key in expected_header:
            self.assertEqual(expected_header[key], hdr[key],
                msg="Failure on %s (%s != %s)" % (key, expected_header[key], hdr[key]))

    def test_swopeldac_read_catalog(self):
        unexpected_value = {}

        hdr, tbl, cattype = open_fits_catalog(self.test_swopeldacfilename)
        self.assertNotEqual(len(unexpected_value), len(hdr))
        self.assertNotEqual(len(unexpected_value), len(tbl))
        self.assertNotEqual(unexpected_value, cattype)

    def test_swopeldac_catalog_read_length(self):
        expected_hdr_len = 135
        expected_tbl_len = len(self.test_swope_ldactable)
        expected_cattype = 'SWOPE_LDAC'

        hdr, tbl, cattype = open_fits_catalog(self.test_swopeldacfilename)

        self.assertEqual(expected_hdr_len, len(hdr))
        self.assertEqual(expected_tbl_len, len(tbl))
        self.assertEqual(expected_cattype, cattype)

    def test_swopeldac_catalog_read_hdr_keyword(self):
        expected_hdr_value = 'Direct/4Kx4K-4'
        expected_hdr_value2 = 0.0056360852283934

        hdr, tbl, cattype = open_fits_catalog(self.test_swopeldacfilename)

        self.assertEqual(expected_hdr_value, hdr['INSTRUME'])
        self.assertEqual(float, type(hdr['PC2_1']))
        self.assertEqual(expected_hdr_value2, hdr['PC2_1'])

    def test_mro_header(self):
        outpath = os.path.join("photometrics", "tests")
        expected_header = fits.Header.fromfile(os.path.join(outpath, "mro_test_header"), sep='\n', endcard=False, padding=False)
        expected_tbl = {}
        expected_cattype = 'MRO'

        hdr, tbl, cattype = open_fits_catalog(self.test_mrofilename)

        self.assertEqual(expected_cattype, cattype)
        self.assertEqual(expected_tbl, tbl)
        for key in expected_header:
            self.assertEqual(expected_header[key], hdr[key],
                msg="Failure on %s (%s != %s)" % (key, expected_header[key], hdr[key]))

    def test_mroldac_read_catalog(self):
        unexpected_value = {}

        hdr, tbl, cattype = open_fits_catalog(self.test_mroldacfilename)
        self.assertNotEqual(len(unexpected_value), len(hdr))
        self.assertNotEqual(len(unexpected_value), len(tbl))
        self.assertNotEqual(unexpected_value, cattype)

    def test_mroldac_catalog_read_length(self):
        expected_hdr_len = 90
        expected_tbl_len = len(self.test_mro_ldactable)
        expected_cattype = 'MRO_LDAC'

        hdr, tbl, cattype = open_fits_catalog(self.test_mroldacfilename)

        self.assertEqual(expected_hdr_len, len(hdr))
        self.assertEqual(expected_tbl_len, len(tbl))
        self.assertEqual(expected_cattype, cattype)

    def test_mroldac_catalog_read_hdr_keyword(self):
        expected_hdr_value = 'MRO2K'
        expected_hdr_value2 = '1.03149'

        hdr, tbl, cattype = open_fits_catalog(self.test_mroldacfilename)

        self.assertEqual(expected_hdr_value, hdr['INSTRUME'])
        self.assertEqual(str, type(hdr['AIRMASS']))
        self.assertEqual(expected_hdr_value2, hdr['AIRMASS'])

    def test_hotpants_header_only(self):
        outpath = os.path.join("photometrics", "tests")
        expected_header = fits.Header.fromfile(os.path.join(outpath, "hotpants_test_header"), sep='\n', endcard=False, padding=False)
        expected_tbl = {}
        expected_cattype = 'HOTPANTS'

        hdr, tbl, cattype = open_fits_catalog(self.test_hotpantsfilename, header_only=True)

        self.assertEqual(expected_cattype, cattype)
        self.assertEqual(expected_tbl, tbl)
        for key in expected_header:
            self.assertEqual(expected_header[key], hdr[key],
                msg="Failure on %s (%s != %s)" % (key, expected_header[key], hdr[key]))

    def test_hotpants_header_convkernel(self):
        outpath = os.path.join("photometrics", "tests")
        expected_header = fits.Header.fromfile(os.path.join(outpath, "hotpants_test_header"), sep='\n', endcard=False, padding=False)
        expected_tbl = QTable(self.test_hotpants_convkernel_table)
        expected_cattype = 'HOTPANTS'

        hdr, tbl, cattype = open_fits_catalog(self.test_hotpantsfilename)

        self.assertEqual(expected_cattype, cattype)
        self.compare_tables(expected_tbl, QTable(tbl))
        for key in expected_header:
            self.assertEqual(expected_header[key], hdr[key],
                msg="Failure on %s (%s != %s)" % (key, expected_header[key], hdr[key]))


class TestConvertValues(FITSUnitTest):

    def test_dateobs_conversion(self):

        expected_value = datetime(2016, 2, 22, 19, 16, 42, 664000)

        value = convert_value('obs_date' , self.test_header['DATE-OBS'])

        self.assertEqual(expected_value, value)

    def test_dateobs_no_frac_seconds(self):

        expected_value = datetime(2016, 2, 22, 19, 16, 42)

        value = convert_value('obs_date' , '2016-02-22T19:16:42')

        self.assertEqual(expected_value, value)

    def test_swope_block_start(self):

        expected_value = datetime(2022, 9, 24, 22, 30)

        value = convert_value('block_start', '24Sep2022')

        self.assertEqual(expected_value, value)

    def test_swope_block_end(self):

        expected_value = datetime(2022, 9, 25, 10, 30)

        value = convert_value('block_end', '24Sep2022')

        self.assertEqual(expected_value, value)

    def test_bad_astrometric_rms(self):

        expected_value = None

        value = convert_value('astrometric_fit_rms' , '-99/-99 ')

        self.assertEqual(expected_value, value)

    def test_avg_astrometric_rms(self):

        expected_value = 0.15

        value = convert_value('astrometric_fit_rms' , '0.16/0.14 ')

        self.assertAlmostEqual(expected_value, value, 4)

    def test_astrometric_catalog(self):

        expected_value = 'UCAC3'

        value = convert_value('astrometric_catalog' , 'UCAC3@CDS ')

        self.assertEqual(expected_value, value)


    def test_astrometric_catalog_from_esa(self):

        expected_value = 'GAIA-DR4'

        value = convert_value('astrometric_catalog' , 'GAIA-DR4@ESA')

        self.assertEqual(expected_value, value)

    def test_astrometric_epoch(self):

        self.assertEqual(2026.5271, convert_value('astrometric_epoch', 2026.5271))
        self.assertEqual(2026.5271, convert_value('astrometric_epoch', '2026.5271'))
        self.assertIsNone(convert_value('astrometric_epoch', 'UNKNOWN'))
        self.assertIsNone(convert_value('astrometric_epoch', None))

    def test_no_conversion(self):

        expected_value = 100.0

        value = convert_value('exptime' , self.test_header['EXPTIME'])

        self.assertEqual(expected_value, value)

    def test_flux_to_mag(self):

        expected_value = -7.5

        value = convert_value('obs_mag' , 1000.0)

        self.assertEqual(expected_value, value)

    def test_negflux_to_mag(self):

        expected_value = -1.5

        value = convert_value('obs_mag' , -1.5)

        self.assertEqual(expected_value, value)

    def test_flux_to_magerr(self):

        expected_value = self.flux2mag * (10.0/360.0)

        value = convert_value('obs_mag_err' , (10.0, 360.0))

        self.assertEqual(expected_value, value)

    def test_ra_to_decimal_degrees(self):

        expected_value = 86.7366375  # conversion of 05:46:56.793 to decimal degrees

        value = convert_value('field_center_ra', '05:46:56.793')

        self.assertAlmostEqual(expected_value, value, 7)

    def test_dec_to_decimal_degrees(self):

        expected_value = -27.7043417  # conversion of -27:42:15.63 to decimal degrees

        value = convert_value('field_center_dec', '-27:42:15.63')

        self.assertAlmostEqual(expected_value, value, 7)

    def test_field_width(self):

        expected_value = '15.7846m'  # 2028 pixels x 0.467"/pixel converted to arcmin

        value = convert_value('field_width', (2028, 0.467))

        self.assertEqual(expected_value, value)

    def test_field_height(self):

        expected_value = '15.8624m'  # 2038 pixels x 0.467"/pixel converted to arcmin

        value = convert_value('field_height', (2038, 0.467))

        self.assertEqual(expected_value, value)

    def test_mu_threshold(self):

        expected_value = 34.158398

        value = convert_value('mu_threshold', (-5.4871593, 0.467))

        self.assertAlmostEqual(expected_value, value, 5)

    def test_lcogt_instrument1(self):

        expected_value = 'ep04'

        value = convert_value('instrument', 'ep04')

        self.assertEqual(expected_value, value)

    def test_lcogt_instrument2(self):

        expected_value = 'fa01'

        value = convert_value('instrument', 'fa01')

        self.assertEqual(expected_value, value)

    def test_lcogt_instrument3(self):

        expected_value = 'kb82'

        value = convert_value('instrument', 'kb82')

        self.assertEqual(expected_value, value)

    def test_lcogt_instrument4(self):

        expected_value = 'sq30'

        value = convert_value('instrument', 'sq30')

        self.assertEqual(expected_value, value)

    def test_swope_instrument1(self):

        expected_value = 'D4K4'

        value = convert_value('instrument', 'Direct/4Kx4K-4')

        self.assertEqual(expected_value, value)

    def test_mro_instrument1(self):

        expected_value = 'MR2K'

        value = convert_value('instrument', 'MRO2K')

        self.assertEqual(expected_value, value)

    def test_mro_instrument2(self):

        expected_value = 'MR2K'

        value = convert_value('instrument', 'Andor Tech')

        self.assertEqual(expected_value, value)


class FITSReadHeader(FITSUnitTest):

    def test_header(self):

        obs_date = datetime.strptime(self.test_header['DATE-OBS'], '%Y-%m-%dT%H:%M:%S.%f')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : self.test_header['ENCID'],
                            'site_id' : self.test_header['SITEID'],
                            'tel_id' : self.test_header['TELID'],
                            'instrument' : self.test_header['INSTRUME'],
                            'filter'     : self.test_header['FILTER'],
                            'framename'  : self.test_header['ORIGNAME'],
                            'exptime'    : self.test_header['EXPTIME'],
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=self.test_header['EXPTIME'] / 2.0),
                            'field_center_ra' : Angle(self.test_header['RA'], unit=u.hour).deg,
                            'field_center_dec' : Angle(self.test_header['DEC'], unit=u.deg).deg,
                            'field_width'   : '15.7846m',
                            'field_height'  : '15.8624m',
                            'pixel_scale'   : self.test_header['SECPIX'],
                            'zeropoint'     : self.test_header['L1ZP'],
                            'zeropoint_err' : self.test_header['L1ZPERR'],
                            'zeropoint_src' : self.test_header['L1ZPSRC'],
                            'fwhm'          : self.test_header['L1FWHM'],
                            'astrometric_fit_rms'    : None,
                            'astrometric_fit_status' : self.test_header['WCSERR'],
                            'astrometric_fit_nstars' : self.test_header['WCSMATCH'],
                            'astrometric_catalog'    : 'UCAC3',
                            'gain'          : self.test_header['GAIN'],
                            'saturation'    : self.test_header['SATURATE'],
                            'sextractor_aperture_diameters_pixels' : [2.14, 6.42, 10.71, 14.99],
                          }

        header, table, cattype = open_fits_catalog(self.test_filename)
        frame_header = get_catalog_header(header)

        self.assertEqual(expected_params, frame_header)

    def test_ldac_header(self):
        obs_date = datetime.strptime('2016-04-28T20:11:54.303', '%Y-%m-%dT%H:%M:%S.%f')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160428-0141-e00.fits',
                            'exptime'    : 115.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=115.0 / 2.0),
                            'field_center_ra'  : Angle('14:39:19.402', unit=u.hour).deg,
                            'field_center_dec' : Angle('-09:46:03.82', unit=u.deg).deg,
                            'field_width'   : '15.8779m',
                            'field_height'  : '15.9562m',
                            'pixel_scale'   : 0.46976,
                            'reduction_level' : 91,
                            'zeropoint'     : -99.0,
                            'zeropoint_err' : -99.0,
                            'zeropoint_src' : 'NOT_FIT(LCOGTCAL-V0.0.2-r8174)',
                            'fwhm'          : 2.886,
                            'astrometric_fit_rms'    : (0.13495+0.15453)/2.0,
                            'astrometric_fit_status' : 0,
                            'astrometric_fit_nstars' : 22,
                            'astrometric_catalog'    : 'UCAC4',
                            'wcs'                    : self.test_ldacwcs,
                            'aperture_radius_pixels' : 2.5,
                            'aperture_radius_arcsec' : 2.5*self.test_ldac_pixscale,
                            'sextractor_aperture_diameters_pixels' : [5.0],
                          }
        expected_cattype = "FITS_LDAC"

        header, table, cattype = open_fits_catalog(self.test_ldacfilename)
        self.assertEqual(expected_cattype, cattype)
        frame_header = get_catalog_header(header, "FITS_LDAC")

        self.compare_headers(expected_params, frame_header)

    def test_banzai_header(self):
        obs_date = datetime.strptime('2016-06-06T22:48:14', '%Y-%m-%dT%H:%M:%S')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'block_start' : datetime(2016, 6, 6, 22, 24, 44),
                            'block_end' : datetime(2016, 6, 6, 22, 49, 38),
                            'groupid' : 'XL8B85F_K92-20160607_ToO',
                            'object_name' : 'XL8B85F',
                            'proposal' : 'LCO2016A-021',
                            'request_number' : '0000622341',
                            'tracking_number' : '0000172724',
                            'num_exposures' : 12,
                            'saturation' : 0.0,
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160606-0396-e00.fits',
                            'exptime'    : 100.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=100.0 / 2.0),
                            'field_center_ra'  : Angle('18:11:47.017', unit=u.hour).deg,
                            'field_center_dec' : Angle('+01:16:54.21', unit=u.deg).deg,
                            'field_width'   : '15.8715m',
                            'field_height'  : '15.9497m',
                            'pixel_scale'   : 0.46957,
                            'fwhm'          : 2.110443536975972,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : '2MASS',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_banzaiwcs,
                            'reduction_level' : 91,
                            'gain'          : 1.0
                          }
        expected_cattype = "BANZAI"

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual(expected_cattype, cattype)
        frame_header = get_catalog_header(header, "BANZAI")

        self.compare_headers(expected_params, frame_header)

    def test_banzai_header_zeropoint_aperture(self):
        header = open_fits_catalog(self.test_banzaifilename)[0]

        self.assertNotIn('zeropoint_aperture_pixels', get_catalog_header(header, "BANZAI"))

        header['L1ZPAPER'] = 6.0
        self.assertEqual(6.0, get_catalog_header(header, "BANZAI")['zeropoint_aperture_pixels'])

    def test_banzai_header_gaiadr2(self):
        obs_date = datetime.strptime('2016-06-06T22:48:14', '%Y-%m-%dT%H:%M:%S')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'block_start' : datetime(2016, 6, 6, 22, 24, 44),
                            'block_end' : datetime(2016, 6, 6, 22, 49, 38),
                            'groupid' : 'XL8B85F_K92-20160607_ToO',
                            'object_name' : 'XL8B85F',
                            'proposal' : 'LCO2016A-021',
                            'request_number' : '0000622341',
                            'tracking_number' : '0000172724',
                            'num_exposures' : 12,
                            'saturation' : 0.0,
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160606-0396-e00.fits',
                            'exptime'    : 100.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=100.0 / 2.0),
                            'field_center_ra'  : Angle('18:11:47.017', unit=u.hour).deg,
                            'field_center_dec' : Angle('+01:16:54.21', unit=u.deg).deg,
                            'field_width'   : '15.8715m',
                            'field_height'  : '15.9497m',
                            'pixel_scale'   : 0.46957,
                            'fwhm'          : 2.110443536975972,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : 'GAIA-DR2',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_banzaiwcs,
                            'reduction_level' : 91,
                            'gain'          : 1.0
                          }
        expected_cattype = "BANZAI"

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual(expected_cattype, cattype)
        # Modify PIPEVER to version number after switch to solving with GAIA-DR2
        header['PIPEVER'] = '0.20.0  '
        frame_header = get_catalog_header(header, "BANZAI")

        self.compare_headers(expected_params, frame_header)

    def test_banzai_header_astrometric_epoch(self):

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual("BANZAI", cattype)

        # No WCSREPOC keyword (frame fitted before proper motion propagation): no key
        frame_header = get_catalog_header(header, "BANZAI")
        self.assertNotIn('astrometric_epoch', frame_header)

        header['WCSREPOC'] = (2026.5271, 'Epoch of astrom ref catalog (Julian yr, TT)')
        frame_header = get_catalog_header(header, "BANZAI")
        self.assertEqual(2026.5271, frame_header['astrometric_epoch'])

    def test_banzai_header_gaiadr2_devversion(self):
        obs_date = datetime.strptime('2016-06-06T22:48:14', '%Y-%m-%dT%H:%M:%S')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'block_start' : datetime(2016, 6, 6, 22, 24, 44),
                            'block_end' : datetime(2016, 6, 6, 22, 49, 38),
                            'groupid' : 'XL8B85F_K92-20160607_ToO',
                            'object_name' : 'XL8B85F',
                            'proposal' : 'LCO2016A-021',
                            'request_number' : '0000622341',
                            'tracking_number' : '0000172724',
                            'num_exposures' : 12,
                            'saturation' : 0.0,
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160606-0396-e00.fits',
                            'exptime'    : 100.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=100.0 / 2.0),
                            'field_center_ra'  : Angle('18:11:47.017', unit=u.hour).deg,
                            'field_center_dec' : Angle('+01:16:54.21', unit=u.deg).deg,
                            'field_width'   : '15.8715m',
                            'field_height'  : '15.9497m',
                            'pixel_scale'   : 0.46957,
                            'fwhm'          : 2.110443536975972,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : 'GAIA-DR2',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_banzaiwcs,
                            'reduction_level' : 91,
                            'gain'          : 1.0
                          }
        expected_cattype = "BANZAI"

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual(expected_cattype, cattype)
        # Modify PIPEVER to version number after switch to solving with GAIA-DR2
        header['PIPEVER'] = '0.20.0dev1234'
        frame_header = get_catalog_header(header, "BANZAI")

        self.compare_headers(expected_params, frame_header)

    def test_banzai_header_gaiadr2_version1_0(self):
        obs_date = datetime.strptime('2016-06-06T22:48:14', '%Y-%m-%dT%H:%M:%S')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'block_start' : datetime(2016, 6, 6, 22, 24, 44),
                            'block_end' : datetime(2016, 6, 6, 22, 49, 38),
                            'groupid' : 'XL8B85F_K92-20160607_ToO',
                            'object_name' : 'XL8B85F',
                            'proposal' : 'LCO2016A-021',
                            'request_number' : '0000622341',
                            'tracking_number' : '0000172724',
                            'num_exposures' : 12,
                            'saturation' : 0.0,
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160606-0396-e00.fits',
                            'exptime'    : 100.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=100.0 / 2.0),
                            'field_center_ra'  : Angle('18:11:47.017', unit=u.hour).deg,
                            'field_center_dec' : Angle('+01:16:54.21', unit=u.deg).deg,
                            'field_width'   : '15.8715m',
                            'field_height'  : '15.9497m',
                            'pixel_scale'   : 0.46957,
                            'fwhm'          : 2.110443536975972,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : 'GAIA-DR2',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_banzaiwcs,
                            'reduction_level' : 91,
                            'gain'          : 1.0
                          }
        expected_cattype = "BANZAI"

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual(expected_cattype, cattype)
        # Modify PIPEVER to version number after switch to solving with GAIA-DR2
        header['PIPEVER'] = '1.0.42'
        frame_header = get_catalog_header(header, "BANZAI")

        self.compare_headers(expected_params, frame_header)

    def test_banzai_header_bad_version(self):
        obs_date = datetime.strptime('2016-06-06T22:48:14', '%Y-%m-%dT%H:%M:%S')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'block_start' : datetime(2016, 6, 6, 22, 24, 44),
                            'block_end' : datetime(2016, 6, 6, 22, 49, 38),
                            'groupid' : 'XL8B85F_K92-20160607_ToO',
                            'object_name' : 'XL8B85F',
                            'proposal' : 'LCO2016A-021',
                            'request_number' : '0000622341',
                            'tracking_number' : '0000172724',
                            'num_exposures' : 12,
                            'saturation' : 0.0,
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160606-0396-e00.fits',
                            'exptime'    : 100.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=100.0 / 2.0),
                            'field_center_ra'  : Angle('18:11:47.017', unit=u.hour).deg,
                            'field_center_dec' : Angle('+01:16:54.21', unit=u.deg).deg,
                            'field_width'   : '15.8715m',
                            'field_height'  : '15.9497m',
                            'pixel_scale'   : 0.46957,
                            'fwhm'          : 2.110443536975972,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : '2MASS',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_banzaiwcs,
                            'reduction_level' : 91,
                            'gain'          : 1.0
                          }
        expected_cattype = "BANZAI"

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual(expected_cattype, cattype)
        # Modify PIPEVER to version number after switch to solving with GAIA-DR2
        header['PIPEVER'] = 'wibble'
        frame_header = get_catalog_header(header, "BANZAI")

        self.compare_headers(expected_params, frame_header)

    def test_banzai_header_blank_version(self):
        obs_date = datetime.strptime('2016-06-06T22:48:14', '%Y-%m-%dT%H:%M:%S')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'block_start' : datetime(2016, 6, 6, 22, 24, 44),
                            'block_end' : datetime(2016, 6, 6, 22, 49, 38),
                            'groupid' : 'XL8B85F_K92-20160607_ToO',
                            'object_name' : 'XL8B85F',
                            'proposal' : 'LCO2016A-021',
                            'request_number' : '0000622341',
                            'tracking_number' : '0000172724',
                            'num_exposures' : 12,
                            'saturation' : 0.0,
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160606-0396-e00.fits',
                            'exptime'    : 100.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=100.0 / 2.0),
                            'field_center_ra'  : Angle('18:11:47.017', unit=u.hour).deg,
                            'field_center_dec' : Angle('+01:16:54.21', unit=u.deg).deg,
                            'field_width'   : '15.8715m',
                            'field_height'  : '15.9497m',
                            'pixel_scale'   : 0.46957,
                            'fwhm'          : 2.110443536975972,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : '2MASS',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_banzaiwcs,
                            'reduction_level' : 91,
                            'gain'          : 1.0
                          }
        expected_cattype = "BANZAI"

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual(expected_cattype, cattype)
        # Modify PIPEVER to blank bad version number
        header['PIPEVER'] = '      '
        frame_header = get_catalog_header(header, "BANZAI")

        self.compare_headers(expected_params, frame_header)

    def test_banzai_header_bad_major_version(self):
        obs_date = datetime.strptime('2016-06-06T22:48:14', '%Y-%m-%dT%H:%M:%S')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'block_start' : datetime(2016, 6, 6, 22, 24, 44),
                            'block_end' : datetime(2016, 6, 6, 22, 49, 38),
                            'groupid' : 'XL8B85F_K92-20160607_ToO',
                            'object_name' : 'XL8B85F',
                            'proposal' : 'LCO2016A-021',
                            'request_number' : '0000622341',
                            'tracking_number' : '0000172724',
                            'num_exposures' : 12,
                            'saturation' : 0.0,
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160606-0396-e00.fits',
                            'exptime'    : 100.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=100.0 / 2.0),
                            'field_center_ra'  : Angle('18:11:47.017', unit=u.hour).deg,
                            'field_center_dec' : Angle('+01:16:54.21', unit=u.deg).deg,
                            'field_width'   : '15.8715m',
                            'field_height'  : '15.9497m',
                            'pixel_scale'   : 0.46957,
                            'fwhm'          : 2.110443536975972,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : '2MASS',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_banzaiwcs,
                            'reduction_level' : 91,
                            'gain'          : 1.0
                          }
        expected_cattype = "BANZAI"

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual(expected_cattype, cattype)
        # Modify PIPEVER to blank bad version number
        header['PIPEVER'] = 'FOO.42.0'
        frame_header = get_catalog_header(header, "BANZAI")

        self.compare_headers(expected_params, frame_header)

    def test_banzai_header_bad_minor_version(self):
        obs_date = datetime.strptime('2016-06-06T22:48:14', '%Y-%m-%dT%H:%M:%S')
        expected_params = { 'site_code'  : 'K92',
                            'enc_id' : 'domb',
                            'site_id' : 'cpt',
                            'tel_id' : '1m0a',
                            'block_start' : datetime(2016, 6, 6, 22, 24, 44),
                            'block_end' : datetime(2016, 6, 6, 22, 49, 38),
                            'groupid' : 'XL8B85F_K92-20160607_ToO',
                            'object_name' : 'XL8B85F',
                            'proposal' : 'LCO2016A-021',
                            'request_number' : '0000622341',
                            'tracking_number' : '0000172724',
                            'num_exposures' : 12,
                            'saturation' : 0.0,
                            'instrument' : 'kb76',
                            'filter'     : 'w',
                            'framename'  : 'cpt1m013-kb76-20160606-0396-e00.fits',
                            'exptime'    : 100.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=100.0 / 2.0),
                            'field_center_ra'  : Angle('18:11:47.017', unit=u.hour).deg,
                            'field_center_dec' : Angle('+01:16:54.21', unit=u.deg).deg,
                            'field_width'   : '15.8715m',
                            'field_height'  : '15.9497m',
                            'pixel_scale'   : 0.46957,
                            'fwhm'          : 2.110443536975972,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : '2MASS',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_banzaiwcs,
                            'reduction_level' : 91,
                            'gain'          : 1.0
                          }
        expected_cattype = "BANZAI"

        header, table, cattype = open_fits_catalog(self.test_banzaifilename)
        self.assertEqual(expected_cattype, cattype)
        # Modify PIPEVER to blank bad version number
        header['PIPEVER'] = '0.BAR.42    '
        frame_header = get_catalog_header(header, "BANZAI")

        self.compare_headers(expected_params, frame_header)

    def test_photpipe_header(self):
        obs_date = datetime.strptime('2022-07-31T03:38:08.692', '%Y-%m-%dT%H:%M:%S.%f')
        expected_params = { 'site_code'  : 'W85',
                            'enc_id' : 'doma',
                            'site_id' : 'lsc',
                            'tel_id' : '1m0a',
                            'instrument' : 'fa15',
                            'filter'     : 'w',
                            'framename'  : 'lsc1m005-fa15-20220730-0319-e00.fits',
                            'exptime'    : 124.973,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=124.973 / 2.0),
                            'field_center_ra'  : Angle('22:48:28.106', unit=u.hour).deg,
                            'field_center_dec' : Angle('-20:48:08.61', unit=u.deg).deg,
                            'field_width'   : '26.5953m',
                            'field_height'  : '26.5953m',
                            'pixel_scale'   : 0.38958,
                            'fwhm'          : -99,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : 'GAIA',
                            'astrometric_fit_rms'    : 0.046402414945362,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'wcs'           : self.test_photpipe_ldacwcs,
                            'reduction_level' : 91,
                            'aperture_radius_pixels' : 11.47,
                            'aperture_radius_arcsec' : round(11.47*self.test_photpipe_ldac_pixscale, 4),
                            'sextractor_aperture_diameters_pixels' : [22.94000053],
                          }
        expected_cattype = "PHOTPIPE_LDAC"

        header, table, cattype = open_fits_catalog(self.test_photpipefilename)
        self.assertEqual(expected_cattype, cattype)
        frame_header = get_catalog_header(header, cattype)

        self.assertEqual(len(expected_params), len(frame_header))
        self.compare_headers(expected_params, frame_header)

    def test_swope_header(self):
        obs_date = datetime.strptime('2022-09-25T03:26:46.0', '%Y-%m-%dT%H:%M:%S.%f')
        expected_params = { 'site_code'  : '304',
                            'site_id'    : 'LCO',   # Las Campanas, not us...
                            'tel_id'     : 'Swope',
                            'instrument' : 'D4K4',
                            'filter'     : 'r',
                            'framename'  : 'ccd1100c1',
                            'exptime'    : 10.0,
                            'num_exposures' : 200,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=10.0 / 2.0),
                            'object_name'   : 'Didymos',
                            'proposal'      : 'SWOPE2022',
                            'block_start' : datetime(2022, 9, 24, 22, 30, 0),
                            'block_end' : datetime(2022, 9, 25, 10, 30, 0),
                            'groupid' : '24Sep2022',
                            'request_number' : '24092022',
                            'tracking_number' : '24092022',
                            'field_center_ra'  : Angle('03:02:30.1', unit=u.hour).deg,
                            'field_center_dec' : Angle('-34:23:35.90', unit=u.deg).deg,
                            'field_width'   : '0.0725m',
                            'field_height'  : '0.0725m',
                            'pixel_scale'   : 0.435,
                            'wcs' : self.test_swope_wcs,
                            'fwhm'          : -99,
                            'astrometric_fit_status' : -99,
                            'astrometric_catalog'    : '2MASS',
                            'astrometric_fit_rms'    : 0.3,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'N/A',
                            'reduction_level' : 71
                          }
        expected_cattype = "SWOPE"

        header, table, cattype = open_fits_catalog(self.test_swopefilename)
        self.assertEqual(expected_cattype, cattype)
        frame_header = get_catalog_header(header, cattype)

        self.compare_headers(expected_params, frame_header)


    def test_mro_nowcs_header(self):
        obs_date = datetime.strptime('2023-02-25T03:38:42.640', '%Y-%m-%dT%H:%M:%S.%f')
        expected_params = { 'site_code'  : 'H01',
                            'site_id'    : 'MRO',
                            'tel_id'     : '2m4 MRO 2.4-meter',
                            'instrument' : 'MR2K',
                            'filter'     : 'VR',
                            'framename'  : 'm230225,0010.fits',
                            'exptime'    : 150.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=150.0 / 2.0),
                            'object_name'   : 'didymosVR',
                            'proposal'      : 'evr_neo',
                            'block_start' : datetime(2023, 2,25, 0, 50, 0),
                            'block_end' : datetime(2023, 2,25, 13, 40, 0),
                            'groupid' : '25Feb2023',
                            'request_number' : '25022023',
                            'tracking_number' : 'MRO-25022023',
                            'field_center_ra'  : Angle('07:20:26.050', unit=u.hour).deg,
                            'field_center_dec' : Angle('+28:58:25.60', unit=u.deg).deg,
                            'field_width'   : '4.5181m',
                            'field_height'  : '4.5181m',
                            'pixel_scale'   : 0.52946,
                            'wcs' : self.test_mro_ldacwcs,
                            'fwhm'          : -99,
                            'astrometric_fit_status' : -99,
                            'astrometric_catalog'    : '',
                            'astrometric_fit_rms'    : -99,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'N/A',
                            'reduction_level' : 61,
                            'xbinning' : 4,
                            'ybinning' : 4,
                          }
        expected_cattype = "MRO"

        header, table, cattype = open_fits_catalog(self.test_mrofilename)
        self.assertEqual(expected_cattype, cattype)
        frame_header = get_catalog_header(header, cattype)

        self.compare_headers(expected_params, frame_header)

    def test_mro_nowcs_header_Vfilter(self):
        obs_date = datetime.strptime('2023-02-25T03:38:42.640', '%Y-%m-%dT%H:%M:%S.%f')
        expected_params = { 'site_code'  : 'H01',
                            'site_id'    : 'MRO',
                            'tel_id'     : '2m4 MRO 2.4-meter',
                            'instrument' : 'MR2K',
                            'filter'     : 'V',
                            'framename'  : 'm230225,0010.fits',
                            'exptime'    : 150.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=150.0 / 2.0),
                            'object_name'   : 'didymosVR',
                            'proposal'      : 'evr_neo',
                            'block_start' : datetime(2023, 2,25, 0, 50, 0),
                            'block_end' : datetime(2023, 2,25, 13, 40, 0),
                            'groupid' : '25Feb2023',
                            'request_number' : '25022023',
                            'tracking_number' : 'MRO-25022023',
                            'field_center_ra'  : Angle('07:20:26.050', unit=u.hour).deg,
                            'field_center_dec' : Angle('+28:58:25.60', unit=u.deg).deg,
                            'field_width'   : '4.5181m',
                            'field_height'  : '4.5181m',
                            'pixel_scale'   : 0.52946,
                            'wcs' : self.test_mro_ldacwcs,
                            'fwhm'          : -99,
                            'astrometric_fit_status' : -99,
                            'astrometric_catalog'    : '',
                            'astrometric_fit_rms'    : -99,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'N/A',
                            'reduction_level' : 61,
                            'xbinning' : 4,
                            'ybinning' : 4,
                          }
        expected_cattype = "MRO"

        header, table, cattype = open_fits_catalog(self.test_mrofilename)
        header['FILTER'] = '4 1'
        self.assertEqual(expected_cattype, cattype)
        frame_header = get_catalog_header(header, cattype)

        self.compare_headers(expected_params, frame_header)

    def test_mro_nowcs_header_Rfilter(self):
        obs_date = datetime.strptime('2023-02-25T03:38:42.640', '%Y-%m-%dT%H:%M:%S.%f')
        expected_params = { 'site_code'  : 'H01',
                            'site_id'    : 'MRO',
                            'tel_id'     : '2m4 MRO 2.4-meter',
                            'instrument' : 'MR2K',
                            'filter'     : 'R',
                            'framename'  : 'm230225,0010.fits',
                            'exptime'    : 150.0,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=150.0 / 2.0),
                            'object_name'   : 'didymosVR',
                            'proposal'      : 'evr_neo',
                            'block_start' : datetime(2023, 2,25, 0, 50, 0),
                            'block_end' : datetime(2023, 2,25, 13, 40, 0),
                            'groupid' : '25Feb2023',
                            'request_number' : '25022023',
                            'tracking_number' : 'MRO-25022023',
                            'field_center_ra'  : Angle('07:20:26.050', unit=u.hour).deg,
                            'field_center_dec' : Angle('+28:58:25.60', unit=u.deg).deg,
                            'field_width'   : '4.5181m',
                            'field_height'  : '4.5181m',
                            'pixel_scale'   : 0.52946,
                            'wcs' : self.test_mro_ldacwcs,
                            'fwhm'          : -99,
                            'astrometric_fit_status' : -99,
                            'astrometric_catalog'    : '',
                            'astrometric_fit_rms'    : -99,
                            'astrometric_fit_nstars' : -4,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'N/A',
                            'reduction_level' : 61,
                            'xbinning' : 4,
                            'ybinning' : 4,
                          }
        expected_cattype = "MRO"

        header, table, cattype = open_fits_catalog(self.test_mrofilename)
        header['FILTER'] = '5 1'
        self.assertEqual(expected_cattype, cattype)
        frame_header = get_catalog_header(header, cattype)

        self.compare_headers(expected_params, frame_header)

    def test_hotpants_header(self):
        obs_date = datetime.strptime('2024-06-10T11:39:15.759', '%Y-%m-%dT%H:%M:%S.%f')
        expected_params = { 'site_code'  : 'E10',
                            'site_id'    : 'coj',
                            'enc_id'     : 'clma',
                            'tel_id'     : '2m0a',
                            'instrument' : 'ep07',
                            'filter'     : 'rp',
                            'framename'  : 'coj2m002-ep07-20240610-0100-e00.fits',
                            'exptime'    : 170.0,
                            'num_exposures' : 2147483647,
                            'obs_date'      : obs_date,
                            'obs_midpoint'  : obs_date + timedelta(seconds=170.0 / 2.0),
                            'object_name'   : '65803',
                            'proposal'      : 'LCO2024A-003',
                            'block_start' : datetime(2024, 6, 10, 11, 15, 0),
                            'block_end' : datetime(2024, 6, 10, 18, 44, 43),
                            'groupid' : '65803_E10-20240610',
                            'request_number' : '3560538',
                            'tracking_number' : '1981246',
                            'trackrate_frac'  : 0.0,
                            'field_center_ra'  : Angle('18:54:18.681', unit=u.hour).deg,
                            'field_center_dec' : Angle('-25:03:11.91', unit=u.deg).deg,
                            'field_width'   : '0.4457m',
                            'field_height'  : '0.4457m',
                            'pixel_scale'   : 0.26743,
                            'wcs' : self.test_hotpants_wcs,
                            'fwhm'          : 2.3214206,
                            'astrometric_fit_status' : 0,
                            'astrometric_catalog'    : 'GAIA-DR2',
                            'astrometric_fit_rms'    : 0.11085,
                            'astrometric_fit_nstars' : 1148,
                            'zeropoint'     : -99,
                            'zeropoint_err' : -99,
                            'zeropoint_src' : 'BANZAI',
                            'reduction_level' : 92,
                            'gain'          : 1.0,
                            'saturation'    : 117760.0
                          }
        expected_cattype = "HOTPANTS"

        header, table, cattype = open_fits_catalog(self.test_hotpantsfilename)
        self.assertEqual(expected_cattype, cattype)
        frame_header = get_catalog_header(header, cattype)

        self.compare_headers(expected_params, frame_header)


class FITSLDACToHeader(SimpleTestCase):

    def setUp(self):

        self.header_array = array(['SIMPLE  =                    T / conforms to FITS standard',
                                   'BITPIX  =                  -32 / array data type',
                                   'NAXIS   =                    2 / number of array dimensions',
                                   'NAXIS1  =                 2028',
                                   'NAXIS2  =                 2038',
                                   'CCDATEMP=  -85.000000000000000 /CCD temperature setpoint in C',
                                   "AIRMASS = '1.03149 '           / Airmass at beginning of exposure",
                                   "COMMENT   FITS (Flexible Image Transport System) format is defined in 'Astronomy",
                                   "COMMENT   and Astrophysics', volume 376, page 359; bibcode: 2001A&A...376..359H"], 
                                   dtype='|U80')

    def test_nocomment(self):

        header = fits_ldac_to_header(self.header_array)

        self.assertEqual(header['BITPIX'], -32)
        self.assertEqual(header.comments['BITPIX'], 'array data type')
        self.assertEqual(header['NAXIS1'], 2028)
        self.assertEqual(header.comments['NAXIS1'], '')
        self.assertEqual(header['NAXIS2'], 2038)
        self.assertEqual(header.comments['NAXIS2'], '')

    def test_comments(self):

        self.header_array[2] = 'NAXIS1  =                 2028 / length of data axis 1'
        self.header_array[3] = 'NAXIS2  =                 2038 /length of data axis 2'

        header = fits_ldac_to_header(self.header_array)

        self.assertEqual(header['BITPIX'], -32)
        self.assertEqual(header.comments['BITPIX'], 'array data type')
        self.assertEqual(type(header['NAXIS1']), int)
        self.assertEqual(header['NAXIS1'], 2028)
        self.assertEqual(header.comments['NAXIS1'], 'length of data axis 1')
        self.assertEqual(type(header['NAXIS2']), int)
        self.assertEqual(header['NAXIS2'], 2038)
        self.assertEqual(header.comments['NAXIS2'], 'length of data axis 2')
        self.assertEqual(type(header['CCDATEMP']), float)
        self.assertEqual(header['CCDATEMP'], -85)
        self.assertEqual(header.comments['CCDATEMP'], 'CCD temperature setpoint in C')
        self.assertEqual(type(header['AIRMASS']), str)
        self.assertEqual(header['AIRMASS'], '1.03149')
        self.assertEqual(header.comments['AIRMASS'], 'Airmass at beginning of exposure')


class FITSSubsetCatalogTable(FITSUnitTest):

    def test_dimensions(self):
        expected_rows = 360
        expected_columns = 15

        hdr_mapping, tbl_mapping = oracdr_catalog_mapping()
        new_table = subset_catalog_table(self.test_table, tbl_mapping)

        self.assertEqual(expected_rows, len(new_table))
        self.assertEqual(expected_columns, len(new_table.colnames))

    def test_ldac_dimensions(self):
        expected_rows = 974
        expected_columns = 15

        hdr_mapping, tbl_mapping = fitsldac_catalog_mapping()
        new_table = subset_catalog_table(self.test_ldactable, tbl_mapping)

        self.assertEqual(expected_rows, len(new_table))
        self.assertEqual(expected_columns, len(new_table.colnames))


class FITSReadCatalog(FITSUnitTest):

    def test_first_item(self):

        expected_catalog = self.basic_table
        expected_catalog.add_row({ 'ccd_x' : 106.11763763,
                                   'ccd_y' :  18.61132812,
                                   'major_axis'  : 1.87925231,
                                   'minor_axis'  : 1.74675643,
                                   'ccd_pa'      : -79.38792419,
                                   'obs_ra'  :  86.868051829832439,
                                   'obs_dec' : -27.575127242664802,
                                   'obs_ra_err'  : 7.464116913258858e-06,
                                   'obs_dec_err' : 7.516842315248245e-06,
                                   'obs_mag'      : -2.5*log10(11228.246),
                                   'obs_mag_err'  : 0.037939535221954708,
                                   'obs_sky_bkgd' : 746.41577148,
                                   'flags' : 0,
                                   'flux_max' : 486.95441,
                                   'threshold' : 43.438805,
                                 })

        catalog_items = get_catalog_items_old(self.test_header, self.table_firstitem)

        self.assertEqual(expected_catalog, catalog_items)

    def test_last_item(self):

        expected_catalog = self.basic_table
        expected_catalog.add_row({ 'ccd_x' : 1067.94714355,
                                   'ccd_y' :  1973.74450684,
                                   'major_axis'  : 2.7380364,
                                   'minor_axis'  : 2.454973,
                                   'ccd_pa'      : 85.39698792,
                                   'obs_ra'  :  86.727294383019555,
                                   'obs_dec' : -27.82876912480173,
                                   'obs_ra_err'  : 1.5709768391021522e-06,
                                   'obs_dec_err' : 1.733559011455713e-06,
                                   'obs_mag' : -2.5*log10(215428.83),
                                   'obs_mag_err'  : self.flux2mag * self.table_lastitem['FLUXERR_AUTO']/self.table_lastitem['FLUX_AUTO'],
                                   'obs_sky_bkgd' : 744.8538208,
                                   'flags' : 0,
                                   'flux_max' : 9418.0869,
                                   'threshold' : 43.438805,
                                 })

        catalog_items = get_catalog_items_old(self.test_header, self.table_lastitem)

        self.assertEqual(expected_catalog, catalog_items)

    def test_reject_item_flags24(self):

        expected_catalog = self.basic_table

        catalog_items = get_catalog_items_old(self.test_header, self.table_item_flags24)

        self.assertEqual(len(expected_catalog), len(catalog_items))

    def test_accept_item_flags24(self):

        expected_catalog = self.basic_table
        expected_catalog.add_row({ 'ccd_x' :  234.52952576,
                                   'ccd_y' :    8.05962372,
                                   'major_axis'  : 2.38448,
                                   'minor_axis'  : 2.3142395,
                                   'ccd_pa'      : 54.71178436,
                                   'obs_ra'  :  86.849261129458455,
                                   'obs_dec' : -27.573775115523741,
                                   'obs_ra_err'  : 3.1925407884572581e-06,
                                   'obs_dec_err' : 2.9221911507086037e-06,
                                   'obs_mag' : -2.5*log10(67883.703125),
                                   'obs_mag_err'  : self.flux2mag * self.table_item_flags24['FLUXERR_AUTO']/self.table_item_flags24['FLUX_AUTO'],
                                   'obs_sky_bkgd' : 741.20977783,
                                   'flags' : 24,
                                   'flux_max' : 2913.0918,
                                   'threshold' : 43.438805,
                                 })

        catalog_items = get_catalog_items_old(self.test_header, self.table_item_flags24, flag_filter=24)

        self.compare_tables(expected_catalog, catalog_items, 9)

    def test_first_item_with_bad_zeropoint(self):

        expected_catalog = self.basic_table
        expected_catalog.add_row({ 'ccd_x' : 106.11763763,
                                   'ccd_y' :  18.61132812,
                                   'major_axis'  : 1.87925231,
                                   'minor_axis'  : 1.74675643,
                                   'ccd_pa'      : -79.38792419,
                                   'obs_ra'  :  86.868051829832439,
                                   'obs_dec' : -27.575127242664802,
                                   'obs_ra_err'  : 7.464116913258858e-06,
                                   'obs_dec_err' : 7.516842315248245e-06,
                                   'obs_mag'      : -2.5*log10(11228.246),
                                   'obs_mag_err'  : 0.037939535221954708,
                                   'obs_sky_bkgd' : 746.41577148,
                                   'flags' : 0,
                                   'flux_max' : 486.95441,
                                   'threshold' : 43.438805,
                                 })

        header_items = {'zeropoint' : -99}
        catalog_items = get_catalog_items_old(header_items, self.table_firstitem)

        self.assertEqual(expected_catalog, catalog_items)

    def test_first_item_with_good_zeropoint(self):

        header_items = {'zeropoint' : 23.0}
        expected_catalog = self.basic_table
        expected_catalog.add_row({ 'ccd_x' : 106.11763763,
                                   'ccd_y' :  18.61132812,
                                   'major_axis'  : 1.87925231,
                                   'minor_axis'  : 1.74675643,
                                   'ccd_pa'      : -79.38792419,
                                   'obs_ra'  :  86.868051829832439,
                                   'obs_dec' : -27.575127242664802,
                                   'obs_ra_err'  : 7.464116913258858e-06,
                                   'obs_dec_err' : 7.516842315248245e-06,
                                   'obs_mag'      : -2.5*log10(11228.246) + header_items['zeropoint'],
                                   'obs_mag_err'  : 0.037939535221954708,
                                   'obs_sky_bkgd' : 746.41577148,
                                   'flags' : 0,
                                   'flux_max' : 486.95441,
                                   'threshold' : 43.438805,
                                 })

        catalog_items = get_catalog_items_old(header_items, self.table_firstitem)

        self.assertEqual(expected_catalog, catalog_items)

    def test_first_item_with_no_zeropoint(self):

        header_items = {'zerowibble' : -99}
        expected_catalog = self.basic_table
        expected_catalog.add_row({ 'ccd_x' : 106.11763763,
                                   'ccd_y' :  18.61132812,
                                   'major_axis'  : 1.87925231,
                                   'minor_axis'  : 1.74675643,
                                   'ccd_pa'      : -79.38792419,
                                   'obs_ra'  : 86.868051829832439,
                                   'obs_dec' : -27.575127242664802,
                                   'obs_ra_err'  : 7.464116913258858e-06,
                                   'obs_dec_err' : 7.516842315248245e-06,
                                   'obs_mag'      : -2.5*log10(11228.246),
                                   'obs_mag_err'  : 0.037939535221954708,
                                   'obs_sky_bkgd' : 746.41577148,
                                   'flags' : 0,
                                   'flux_max' : 486.95441,
                                   'threshold' : 43.438805,
                                 })

        catalog_items = get_catalog_items_old(header_items, self.table_firstitem)

        self.assertEqual(expected_catalog, catalog_items)

    def test_ldac_first_item(self):

        expected_catalog = self.basic_table
        expected_catalog.add_row({ 'ccd_x' : 1375.7452509015964,
                                   'ccd_y' :  42.12366067399433,
                                   'major_axis'  : 1.88223171,
                                   'minor_axis'  : 1.73628092,
                                   'ccd_pa'      : 7.76751757,
                                   'obs_ra'  :  219.7877046646191,
                                   'obs_dec' : -9.6401399241501036,
                                   'obs_ra_err'  : 8.92232262319e-06,
                                   'obs_dec_err' : 8.12455029148e-06,
                                   'obs_mag'      : -2.5*log10(206447.5625) + 00.00,
                                   'obs_mag_err'  : 0.0034573016162758306,
                                   'obs_sky_bkgd' : 343.17666626,
                                   'flags' : 0,
                                   'flux_max' : 5177.54296875,
                                   'threshold' : 29.552521897228782 # Old version using SECPIX: 29.2062811208271
                                 })

        header, table, cattype = open_fits_catalog(self.test_ldacfilename)
        header_items = get_catalog_header(header, cattype)
        catalog_items = get_catalog_items_old(header_items, self.ldac_table_firstitem, "FITS_LDAC")
        self.compare_tables(expected_catalog, catalog_items, 4)


class TestExtractCatalog(FITSUnitTest):

    def setUp(self):
        super(TestExtractCatalog, self).setUp()
        self.temp_dir = tempfile.mkdtemp(prefix='tmp_neox_')

        shutil.copy(os.path.abspath(self.test_bad_ldacfilename), self.temp_dir)
        self.test_bad_ldacfilename = os.path.join(self.temp_dir, os.path.basename(self.test_bad_ldacfilename))
        self.remove = True
        self.debug_print = False

        self.expected_hdrtbl = None
        self.maxDiff = None

    def tearDown(self):
        if self.remove:
            try:
                files_to_remove = glob(os.path.join(self.temp_dir, '*'))
                for file_to_rm in files_to_remove:
                    os.chmod(file_to_rm, stat.S_IWUSR)
                    os.remove(file_to_rm)
            except OSError:
                print("Error removing files in temporary test directory", self.temp_dir)
            try:
                os.rmdir(self.temp_dir)
                if self.debug_print:
                    print("Removed", self.temp_dir)
            except OSError:
                print("Error removing temporary test directory", self.temp_dir)
        else:
            print("Temporary test directory=", self.temp_dir)

    def test_bad_ldac_dontremove_default(self):

        header, table = extract_catalog(self.test_bad_ldacfilename, 'BANZAI_LDAC')

        self.assertTrue(os.path.exists(self.test_bad_ldacfilename))
        self.assertEqual(self.expected_hdrtbl, header)
        self.assertEqual(self.expected_hdrtbl, table)

    def test_bad_ldac_dontremove(self):

        header, table = extract_catalog(self.test_bad_ldacfilename, 'BANZAI_LDAC', remove=False)

        self.assertTrue(os.path.exists(self.test_bad_ldacfilename))
        self.assertEqual(self.expected_hdrtbl, header)
        self.assertEqual(self.expected_hdrtbl, table)

    def test_bad_ldac_remove_bad_perms(self):

        os.chmod(self.test_bad_ldacfilename, 0o000)
        header, table = extract_catalog(self.test_bad_ldacfilename, 'BANZAI_LDAC', remove=True)

        self.assertTrue(os.path.exists(self.test_bad_ldacfilename))
        self.assertEqual(self.expected_hdrtbl, header)
        self.assertEqual(self.expected_hdrtbl, table)

    def test_bad_ldac_remove(self):

        header, table = extract_catalog(self.test_bad_ldacfilename, 'BANZAI_LDAC', remove=True)

        self.assertFalse(os.path.exists(self.test_bad_ldacfilename))
        self.assertEqual(self.expected_hdrtbl, header)
        self.assertEqual(self.expected_hdrtbl, table)

    def test_good_ldac_remove_on(self):

        expected_hdr = {'astrometric_catalog': 'UCAC4',
                       'astrometric_fit_nstars': 22,
                       'astrometric_fit_rms': 0.14473999999999998,
                       'astrometric_fit_status': 0,
                       'exptime': 115.0,
                       'enc_id' : 'domb',
                       'field_center_dec': -9.767727777777779,
                       'field_center_ra': 219.83084166666666,
                       'field_height': '15.9562m',
                       'field_width': '15.8779m',
                       'filter': 'w',
                       'framename': 'cpt1m013-kb76-20160428-0141-e00.fits',
                       'fwhm': 2.886,
                       'instrument': 'kb76',
                       'obs_date': datetime(2016, 4, 28, 20, 11, 54, 303000),
                       'obs_midpoint': datetime(2016, 4, 28, 20, 12, 51, 803000),
                       'pixel_scale': 0.46976,
                       'site_code': 'K92',
                       'site_id' : 'cpt',
                       'tel_id' : '1m0a',
                       'reduction_level' : 91,
                       'zeropoint': -99.0,
                       'zeropoint_err': -99.0,
                       'zeropoint_src': 'NOT_FIT(LCOGTCAL-V0.0.2-r8174)',
                       'wcs' : self.test_ldacwcs,
                       'aperture_radius_pixels' : 2.5,
                       'aperture_radius_arcsec' : round(2.5*self.test_ldac_pixscale, 4),
                       'sextractor_aperture_diameters_pixels' : [5.0]}

        test_ldacfilename = shutil.copy(os.path.abspath(self.test_ldacfilename), self.temp_dir)
        header, table = extract_catalog(test_ldacfilename, 'FITS_LDAC', remove=True)

        self.assertTrue(os.path.exists(test_ldacfilename))
        self.compare_headers(expected_hdr, header)

        self.assertEqual(883, len(table))

    def test_good_ldac(self):

        expected_hdr = {'astrometric_catalog': 'UCAC4',
                       'astrometric_fit_nstars': 22,
                       'astrometric_fit_rms': 0.14473999999999998,
                       'astrometric_fit_status': 0,
                       'enc_id' : 'domb',
                       'exptime': 115.0,
                       'field_center_dec': -9.767727777777779,
                       'field_center_ra': 219.83084166666666,
                       'field_height': '15.9562m',
                       'field_width': '15.8779m',
                       'filter': 'w',
                       'framename': 'cpt1m013-kb76-20160428-0141-e00.fits',
                       'fwhm': 2.886,
                       'instrument': 'kb76',
                       'obs_date': datetime(2016, 4, 28, 20, 11, 54, 303000),
                       'obs_midpoint': datetime(2016, 4, 28, 20, 12, 51, 803000),
                       'pixel_scale': 0.46976,
                       'site_code': 'K92',
                       'site_id' : 'cpt',
                       'tel_id' : '1m0a',
                       'reduction_level' : 91,
                       'zeropoint': -99.0,
                       'zeropoint_err': -99.0,
                       'zeropoint_src': 'NOT_FIT(LCOGTCAL-V0.0.2-r8174)',
                       'wcs' : self.test_ldacwcs,
                       'aperture_radius_pixels' : 2.5,
                       'aperture_radius_arcsec' : round(2.5*self.test_ldac_pixscale, 4),
                       'sextractor_aperture_diameters_pixels' : [5.0]}

        test_ldacfilename = shutil.copy(os.path.abspath(self.test_ldacfilename), self.temp_dir)
        header, table = extract_catalog(test_ldacfilename)

        self.assertTrue(os.path.exists(test_ldacfilename))
        self.compare_headers(expected_hdr, header)

        self.assertEqual(883, len(table))

    def test_photpipe_ldac(self):

        expected_hdr = {'astrometric_catalog': 'GAIA',
                       'astrometric_fit_nstars': -4,
                       'astrometric_fit_rms': 0.046402414945362,
                       'astrometric_fit_status': 0,
                       'exptime': 124.973,
                       'field_center_dec': -20.80239166666667,
                       'field_center_ra': 342.1171083333333,
                       'field_height': '26.5953m',
                       'field_width': '26.5953m',
                       'filter': 'w',
                       'framename': 'lsc1m005-fa15-20220730-0319-e00.fits',
                       'fwhm': 3.335374522705078,
                       'instrument': 'fa15',
                       'obs_date': datetime(2022, 7, 31,  3, 38,  8, 692000),
                       'obs_midpoint': datetime(2022, 7, 31,  3, 39, 11, 178500),
                       'pixel_scale': 0.38958,
                       'site_code': 'W85',
                       'enc_id' : 'doma',
                       'site_id' : 'lsc',
                       'tel_id' : '1m0a',
                       'reduction_level' : 91,
                       'zeropoint': -99.0,
                       'zeropoint_err': -99.0,
                       'zeropoint_src': 'BANZAI',
                       'wcs' : self.test_photpipe_ldacwcs,
                       'aperture_radius_pixels' : 11.47,
                       'aperture_radius_arcsec' : round(11.47*self.test_photpipe_ldac_pixscale, 4),
                       'sextractor_aperture_diameters_pixels' : [22.94000053]}

        test_photpipefilename = shutil.copy(os.path.abspath(self.test_photpipefilename), self.temp_dir)
        header, table = extract_catalog(test_photpipefilename)

        self.assertTrue(os.path.exists(test_photpipefilename))
        self.compare_headers(expected_hdr, header)

        self.assertEqual(651, len(table))

    def test_hotpants(self):

        obs_date = datetime.strptime('2024-06-10T11:39:15.759', '%Y-%m-%dT%H:%M:%S.%f')
        expected_hdr = { 'site_code'  : 'E10',
                         'site_id'    : 'coj',
                         'enc_id'     : 'clma',
                         'tel_id'     : '2m0a',
                         'instrument' : 'ep07',
                         'filter'     : 'rp',
                         'framename'  : 'coj2m002-ep07-20240610-0100-e00.fits',
                         'exptime'    : 170.0,
                         'num_exposures' : 2147483647,
                         'obs_date'      : obs_date,
                         'obs_midpoint'  : obs_date + timedelta(seconds=170.0 / 2.0),
                         'object_name'   : '65803',
                         'proposal'      : 'LCO2024A-003',
                         'block_start' : datetime(2024, 6, 10, 11, 15, 0),
                         'block_end' : datetime(2024, 6, 10, 18, 44, 43),
                         'groupid' : '65803_E10-20240610',
                         'request_number' : '3560538',
                         'tracking_number' : '1981246',
                         'trackrate_frac'  : 0.0,
                         'field_center_ra'  : Angle('18:54:18.681', unit=u.hour).deg,
                         'field_center_dec' : Angle('-25:03:11.91', unit=u.deg).deg,
                         'field_width'   : '0.4457m',
                         'field_height'  : '0.4457m',
                         'pixel_scale'   : 0.26743,
                         'wcs' : self.test_hotpants_wcs,
                         'fwhm'          : 2.3214206,
                         'astrometric_fit_status' : 0,
                         'astrometric_catalog'    : 'GAIA-DR2',
                         'astrometric_fit_rms'    : 0.11085,
                         'astrometric_fit_nstars' : 1148,
                         'zeropoint'     : -99,
                         'zeropoint_err' : -99,
                         'zeropoint_src' : 'BANZAI',
                         'reduction_level' : 92,
                         'gain'          : 1.0,
                         'saturation'    : 117760.0
                        }
        expected_tbl_colnames = [f'region{d}' for d in range(0, 9)]

        test_hotpantsfilename = shutil.copy(os.path.abspath(self.test_hotpantsfilename), self.temp_dir)
        header, table = extract_catalog(test_hotpantsfilename)

        self.assertTrue(os.path.exists(test_hotpantsfilename))
        self.compare_headers(expected_hdr, header)

        self.assertEqual(298, len(table))
        self.assertEqual(expected_tbl_colnames, table.colnames)
        self.assertAlmostEqual(1.483158076784361, table['region0'][1])


class TestRemoveCorruptCatalog(FITSUnitTest):

    def setUp(self):
        super(TestRemoveCorruptCatalog, self).setUp()
        self.temp_dir = tempfile.mkdtemp(prefix='tmp_neox_')

        shutil.copy(os.path.abspath(self.test_bad_ldacfilename), self.temp_dir)
        self.test_bad_ldacfilename = os.path.join(self.temp_dir, os.path.basename(self.test_bad_ldacfilename))

        frame_params = { 'filename' : os.path.basename(self.test_bad_ldacfilename),
                         'midpoint' : datetime(2020, 12, 3, 1, 30, 0),
                         'frametype' : Frame.BANZAI_LDAC_CATALOG
                       }
        self.frame, created = Frame.objects.get_or_create(**frame_params)
        self.expected_hdrtbl = None

        self.remove = True
        self.debug_print = False
        self.maxDiff = None

    def tearDown(self):
        if self.remove:
            try:
                files_to_remove = glob(os.path.join(self.temp_dir, '*'))
                for file_to_rm in files_to_remove:
                    os.chmod(file_to_rm, stat.S_IWUSR)
                    os.remove(file_to_rm)
            except OSError:
                print("Error removing files in temporary test directory", self.temp_dir)
            try:
                os.rmdir(self.temp_dir)
                if self.debug_print:
                    print("Removed", self.temp_dir)
            except OSError:
                print("Error removing temporary test directory", self.temp_dir)
        else:
            print("Temporary test directory=", self.temp_dir)

    def test_single_catalog(self):
        expected_num_removed = 1

        self.assertEqual(1, Frame.objects.count())

        removed, num_removed = remove_corrupt_catalog(self.test_bad_ldacfilename)

        self.assertTrue(removed)
        self.assertEqual(0, Frame.objects.count())
        self.assertEqual(expected_num_removed, num_removed)

    def test_single_catalog_disk_not_found(self):
        expected_num_removed = 1

        frames = Frame.objects.all()
        frame = frames[0]
        frame.filename = 'elp1m006-fa07-20201203-0225-e92_ldac.fits'
        frame.save()

        self.assertEqual(1, frames.count())
        removed, num_removed = remove_corrupt_catalog(os.path.join(self.temp_dir, frame.filename))

        self.assertFalse(removed)
        self.assertEqual(0, Frame.objects.count())
        self.assertEqual(expected_num_removed, num_removed)

    def test_multiple_catalogs_disk_not_found(self):
        expected_num_removed = 2

        frames = Frame.objects.all()
        frame = frames[0]
        frame.filename = 'elp1m006-fa07-20201203-0225-e91_ldac.fits'
        frame.save()

        frame.pk = None
        frame.filename = 'elp1m006-fa07-20201203-0225-e92_ldac.fits'
        frame.save()
        frames = Frame.objects.all()

        self.assertEqual(2, frames.count())
        removed, num_removed = remove_corrupt_catalog(os.path.join(self.temp_dir, frame.filename))

        self.assertFalse(removed)
        self.assertEqual(0, Frame.objects.count())
        self.assertEqual(expected_num_removed, num_removed)

    def test_multiple_catalogs_existing_frame(self):
        expected_num_removed = 2

        frames = Frame.objects.all()
        frame = frames[0]
        frame.filename = 'elp1m006-fa07-20201203-0225-e91.fits'
        frame.frametype = Frame.BANZAI_RED_FRAMETYPE
        frame.save()

        frame.pk = None
        frame.filename = 'elp1m006-fa07-20201203-0225-e91_ldac.fits'
        frame.frametype = Frame.BANZAI_LDAC_CATALOG
        frame.save()

        frame.pk = None
        frame.filename = 'elp1m006-fa07-20201203-0225-e92_ldac.fits'
        frame.frametype = Frame.BANZAI_LDAC_CATALOG
        frame.save()

        frames = Frame.objects.all()
        self.assertEqual(3, frames.count())
        removed, num_removed = remove_corrupt_catalog(os.path.join(self.temp_dir, frame.filename))

        self.assertFalse(removed)
        self.assertEqual(1, Frame.objects.count())
        self.assertEqual(expected_num_removed, num_removed)


class TestUpdateLDACCatalogWCS(FITSUnitTest):

    def setUp(self):
        super(TestUpdateLDACCatalogWCS, self).setUp()
        self.new_test_ldacfilename = self.test_ldacfilename + '.new'
        if os.path.exists(self.new_test_ldacfilename):
            os.unlink(self.new_test_ldacfilename)

    def tearDown(self):
        remove = True
        if os.path.exists(self.new_test_ldacfilename) and remove:
            os.unlink(self.new_test_ldacfilename)

    def test_bad_image_file(self):
        test_file = os.path.join('photometrics', 'tests', '__init__.py')

        expected_status = -1

        status = update_ldac_catalog_wcs(test_file, test_file, False)

        self.assertEqual(expected_status, status)

    def test_bad_image_wcs(self):
        test_file = os.path.join('photometrics', 'tests', 'example-sbig-e10.fits')

        expected_status = -2

        status = update_ldac_catalog_wcs(test_file, test_file, False)

        self.assertEqual(expected_status, status)

    def test_bad_catalog(self):
        test_fits_file = os.path.join('photometrics', 'tests', 'example-good_wcs.fits')
        test_file = os.path.join('photometrics', 'tests', 'example-sbig-e10.fits')

        expected_status = -3

        status = update_ldac_catalog_wcs(test_fits_file, test_file, False)

        self.assertEqual(expected_status, status)

    def test_null_update(self):
        test_fits_file = os.path.abspath(os.path.join('photometrics', 'tests', 'example-good_wcs.fits'))

        expected_status = 0

        status = update_ldac_catalog_wcs(test_fits_file, self.test_ldacfilename, False)

        self.assertEqual(expected_status, status)
        self.assertTrue(os.path.exists(self.test_ldacfilename + '.new'))


class TestDetermineFilenames(TestCase):

    def test_catalog_to_image(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e90.fits'

        filename = determine_filenames('cpt1m013-kb76-20160222-0110-e90_cat.fits')

        self.assertEqual(expected_product, filename)

    def test_ql_catalog_to_image(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e10.fits'

        filename = determine_filenames('cpt1m013-kb76-20160222-0110-e10_cat.fits')

        self.assertEqual(expected_product, filename)

    def test_catalog_to_image_with_path(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e10.fits'

        product = os.path.join('photometrics', 'tests', 'cpt1m013-kb76-20160222-0110-e10_cat.fits')
        filename = determine_filenames(product)

        self.assertEqual(expected_product, filename)

    def test_image_to_catalog(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e90_cat.fits'

        filename = determine_filenames('cpt1m013-kb76-20160222-0110-e90.fits')

        self.assertEqual(expected_product, filename)

    def test_ql_image_to_catalog(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e10_cat.fits'

        filename = determine_filenames('cpt1m013-kb76-20160222-0110-e10.fits')

        self.assertEqual(expected_product, filename)

    def test_catalog_wrong_format(self):

        expected_product = None

        filename = determine_filenames('oracdr_test_catalog.fits')

        self.assertEqual(expected_product, filename)

    def test_banzai_image_to_catalog(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e91.fits'

        filename = determine_filenames('cpt1m013-kb76-20160222-0110-e91.fits')

        self.assertEqual(expected_product, filename)

    def test_banzai_ql_image_to_catalog(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e11.fits'

        filename = determine_filenames('cpt1m013-kb76-20160222-0110-e11.fits')

        self.assertEqual(expected_product, filename)


class TestIncrementRedLevel(TestCase):

    def test_quicklook_image(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e11.fits'
        product = 'cpt1m013-kb76-20160222-0110-e10.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_quicklook_catalog(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e11_cat.fits'
        product = 'cpt1m013-kb76-20160222-0110-e10_cat.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_finalred_image(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e91.fits'
        product = 'cpt1m013-kb76-20160222-0110-e90.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_finalred_catalog(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e91_cat.fits'
        product = 'cpt1m013-kb76-20160222-0110-e90_cat.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_curtisred_image(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e92.fits'
        product = 'cpt1m013-kb76-20160222-0110-e91.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_curtisred_catalog(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e92_cat.fits'
        product = 'cpt1m013-kb76-20160222-0110-e91_cat.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_finalred_ldac_catalog(self):

        expected_product = 'cpt1m013-kb76-20160222-0110-e91_ldac.fits'
        product = 'cpt1m013-kb76-20160222-0110-e90_ldac.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_semiraw_ldac_catalog(self):

        expected_product = 'oracdr_test-e09_ldac.fits'
        product = 'oracdr_test-e08_ldac.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_maxvalue_image(self):

        expected_product = 'lsc0m4990kb29-20160420-0099-e99.fits'
        product = 'lsc0m4990kb29-20160420-0099-e99.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_swope_image(self):

        expected_product = 'rccd1088-e72.fits'
        product = 'rccd1088.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)

    def test_swope_ldac_catalog(self):

        expected_product = 'rccd1088-e72_ldac.fits'
        product = 'rccd1088_ldac.fits'

        filename = increment_red_level(product)

        self.assertEqual(expected_product, filename)


class ExternalCodeUnitTest(TestCase):

    def __init__(self, *args, **kwargs):
        super(ExternalCodeUnitTest, self).__init__(*args, **kwargs)
        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')

        self.debug_print = False

    def tearDown(self):
        remove = True
        if remove:
            try:
                shutil.rmtree(self.test_dir)
                if self.debug_print:
                    print("Removed", self.test_dir)
            except OSError:
                print("Error removing temporary test directory", self.test_dir)
        else:
            print("NOT removing temporary test directory", self.test_dir)

class TestUpdateZeropoint(SimpleTestCase):

    def setUp(self):
        self.header = {'zeropoint': -99.0, 'zeropoint_err': -99.0, 'zeropoint_src': 'N/A'}
        self.table = Table({'obs_mag': [-10.0, -11.0], 'obs_mag_err': [0.01, 0.02]})

    def test_records_aperture_the_fluxes_were_measured_in(self):
        self.header['aperture_radius_pixels'] = 6.0

        header, table = update_zeropoint(self.header, self.table, 28.0, 0.05)

        self.assertEqual(28.0, header['zeropoint'])
        self.assertEqual(0.05, header['zeropoint_err'])
        self.assertEqual(6.0, header['zeropoint_aperture_pixels'])
        assert_allclose([18.0, 17.0], table['obs_mag'])

    def test_no_aperture_in_image_headers(self):
        header, _ = update_zeropoint(self.header, self.table, 28.0, 0.05)

        self.assertEqual(28.0, header['zeropoint'])
        self.assertNotIn('zeropoint_aperture_pixels', header)

    def test_fitted_aperture_from_the_fit_wins(self):
        self.header['aperture_radius_pixels'] = 2.565
        table = Table({'obs_mag': [[-10.0, -10.5, -11.0], [-11.0, -11.5, -12.0]],
                       'obs_mag_err': [[0.01, 0.01, 0.01], [0.02, 0.02, 0.02]]})

        header, _ = update_zeropoint(self.header, table, 28.0, 0.05, include_zperr=False, zp_aperture_pix=11.0)

        self.assertEqual(11.0, header['zeropoint_aperture_pixels'])

    def test_multi_aperture_catalog_leaves_aperture_unrecorded(self):
        # SEXAPED1 describes the first aperture but the fit uses a later column of the 2-D obs_mag
        self.header['aperture_radius_pixels'] = 2.565
        table = Table({'obs_mag': [[-10.0, -10.5, -11.0], [-11.0, -11.5, -12.0]],
                       'obs_mag_err': [[0.01, 0.01, 0.01], [0.02, 0.02, 0.02]]})

        # include_zperr=False as the pipeline does (ZeropointProcessPipeline.do_pipeline)
        header, table = update_zeropoint(self.header, table, 28.0, 0.05, include_zperr=False)

        self.assertEqual(28.0, header['zeropoint'])
        self.assertNotIn('zeropoint_aperture_pixels', header)
        assert_allclose([[18.0, 17.5, 17.0], [17.0, 16.5, 16.0]], table['obs_mag'])


class TestReadSextractorApertures(SimpleTestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.addCleanup(shutil.rmtree, self.test_dir)

    def write_config(self, *lines):
        config_file = os.path.join(self.test_dir, 'test.conf')
        with open(config_file, 'w') as fh:
            fh.write('\n'.join(lines) + '\n')
        return config_file

    def test_multiaper_config(self):
        config_file = os.path.join('photometrics', 'configs', 'sextractor_neox_ldac_multiaper.conf')

        diameters, zp_index = read_sextractor_apertures(config_file)

        assert_allclose([5.13, 10.27, 15.40, 20.53, 22.00, 25.67, 30.80, 35.93, 41.06, 46.20, 51.33], diameters)
        self.assertEqual(22.00, diameters[zp_index])

    def test_single_aperture_config_needs_no_marker(self):
        config_file = os.path.join('photometrics', 'configs', 'sextractor_neox_ldac.conf')

        diameters, zp_index = read_sextractor_apertures(config_file)

        self.assertEqual((1, 0), (len(diameters), zp_index))

    def test_spaces_comments_and_commented_out_lines(self):
        config_file = self.write_config('#PHOT_APERTURES 1.0,2.0  # an old set',
                                        'PHOT_APERTURES\t2.94, 5.87,8.81 \t# diameters',
                                        '# NEOX_ZP_APERTURE 5.87  # fitted',
                                        'PHOT_AUTOPARAMS 2.5, 3.5')

        self.assertEqual(([2.94, 5.87, 8.81], 1), read_sextractor_apertures(config_file))

    def test_several_apertures_without_marker(self):
        config_file = self.write_config('PHOT_APERTURES 4.0,6.0,8.0')

        with self.assertRaisesRegex(NeoException, 'no #NEOX_ZP_APERTURE line'):
            read_sextractor_apertures(config_file)

    def test_marker_not_an_aperture(self):
        config_file = self.write_config('PHOT_APERTURES 4.0,6.0,8.0', '#NEOX_ZP_APERTURE 7.0')

        with self.assertRaisesRegex(NeoException, 'not one of its PHOT_APERTURES'):
            read_sextractor_apertures(config_file)

    def test_no_apertures(self):
        config_file = self.write_config('#PHOT_APERTURES 4.0', 'DETECT_THRESH 3.0')

        with self.assertRaisesRegex(NeoException, 'No PHOT_APERTURES'):
            read_sextractor_apertures(config_file)


class TestMultiApertureLDAC(SimpleTestCase):
    """A Sinistro 2x2 (fa20, 0.78"/pix) LDAC extracted with sextractor_neox_ldac_multiaper.conf
    (11 apertures, 5.13..51.33 px diameter) and then zeropointed by proc-zeropoint as BANZAI_LDAC."""

    multiaper_diameters_px = [5.13, 10.27, 15.40, 20.53, 22.00, 25.67, 30.80, 35.93, 41.06, 46.20, 51.33]

    def setUp(self):
        self.test_filename = os.path.join('photometrics', 'tests', 'banzai_test_multiaper_ldac.fits')

    def test_sextractor_records_only_four_apertures(self):
        header, table, cattype = open_fits_catalog(self.test_filename)

        # proc-zeropoint overrides the detected type with the origin's final_catalog_type (BANZAI_LDAC)
        self.assertEqual('FITS_LDAC', cattype)
        self.assertEqual((327, 11), table['FLUX_APER'].shape)
        assert_allclose(self.multiaper_diameters_px[:4], [header[f'SEXAPED{i}'] for i in range(1, 5)], atol=1e-5)
        self.assertNotIn('SEXAPED5', header)

    def test_extract_catalog_gives_first_aperture_and_2d_mags(self):
        header, table = extract_catalog(self.test_filename, 'BANZAI_LDAC', flag_filter=7)

        self.assertEqual((292, 11), table['obs_mag'].shape)
        self.assertAlmostEqual(self.multiaper_diameters_px[0] / 2.0, header['aperture_radius_pixels'], places=5)
        self.assertAlmostEqual(24.555, header['zeropoint'], places=3)

    def test_extract_catalog_records_the_four_apertures_sextractor_wrote(self):
        header, _ = extract_catalog(self.test_filename, 'BANZAI_LDAC', flag_filter=7)

        assert_allclose(self.multiaper_diameters_px[:4], header['sextractor_aperture_diameters_pixels'], atol=1e-5)

    def test_update_zeropoint_does_not_record_first_aperture_as_zp_aperture(self):
        header, table = extract_catalog(self.test_filename, 'BANZAI_LDAC', flag_filter=7)
        header['zeropoint'] = -99.0

        header, table = update_zeropoint(header, table, 24.555, 0.066, include_zperr=False)

        self.assertAlmostEqual(24.555, header['zeropoint'], places=3)
        self.assertNotIn('zeropoint_aperture_pixels', header)


class UpdateFrameZeropointTest(FITSUnitTest):

    def setUp(self):

        # Create test body
        params = {  'provisional_name' : 'N999r0q',
                    'abs_mag'       : 21.0,
                    'slope'         : 0.15,
                    'epochofel'     : '2015-03-19 00:00:00',
                    'meananom'      : 325.2636,
                    'argofperih'    : 85.19251,
                    'longascnode'   : 147.81325,
                    'orbinc'        : 8.34739,
                    'eccentricity'  : 0.1896865,
                    'meandist'      : 1.2176312,
                    'source_type'   : 'U',
                    'elements_type' : 'MPC_MINOR_PLANET',
                    'active'        : True,
                    'origin'        : 'M',
                    }
        self.body_with_provname, created = Body.objects.get_or_create(**params)

        # Create test proposal
        neo_proposal_params = { 'code'  : 'LCO2015A-009',
                                'title' : 'LCOGT NEO Follow-up Network'
                              }
        self.neo_proposal, created = Proposal.objects.get_or_create(**neo_proposal_params)

        # Create test block
        sblock_params = {
                         'body'     : self.body_with_provname,
                         'proposal' : self.neo_proposal,
                         'groupid'  : self.body_with_provname.current_name() + '_CPT-20150420',
                         'block_start' : parse('2017-03-08 05:05:00'),
                         'block_end'   : parse('2017-03-08 05:22:36'),
                         'tracking_number' : '0000358587',
                         'active'   : False
                       }
        self.test_sblock = SuperBlock.objects.create(**sblock_params)
        block_params = { 'telclass' : '1m0',
                         'site'     : 'LSC',
                         'body'     : self.body_with_provname,
                         'superblock' : self.test_sblock,
                         'block_start' : parse('2017-03-08 05:05:00'),
                         'block_end'   : parse('2017-03-08 05:22:36'),
                         'request_number' : '0001358587',
                         'num_exposures' : 6,
                         'exp_length' : 120.0,
                         'active'   : False
                       }
        self.test_block = Block.objects.create(**block_params)

        self.test_header = { 'astrometric_catalog': '2MASS',
                        'astrometric_fit_nstars': -4,
                        'astrometric_fit_rms': 0.3,
                        'astrometric_fit_status': 0,
                        'exptime': 120.0,
                        'field_center_dec': -28.85420305555556,
                        'field_center_ra': 131.64724583333333,
                        'field_height': '26.5940m',
                        'field_width': '26.5940m',
                        'filter': 'w',
                        'framename': 'lsc1m005-fl15-20170307-0121-e00.fits',
                        'fwhm': 1.908032083525876,
                        'instrument': 'fl15',
                        'obs_date': datetime(2017, 3, 8, 5, 5, 40, 100000),
                        'obs_midpoint': datetime(2017, 3, 8, 5, 6, 40, 100000),
                        'pixel_scale': 0.38956,
                        'reduction_level': 91,
                        'site_code': 'W85',
                        'zeropoint': 29.6113857745,
                        'zeropoint_err': 0.0414642608048,
                        'zeropoint_src': 'N/A'
                      }

        # Create test frame
        frame_params = {    'sitecode': 'W85',
                            'instrument': 'fl15',
                            'filter': 'w',
                            'filename': 'lsc1m005-fl15-20170307-0121-e91.fits',
                            'exptime': 120.0,
                            'midpoint': datetime(2017, 3, 8, 5, 6, 40),
                            'block': self.test_block,
                            'zeropoint': -99,
                            'zeropoint_err': -99,
                            'fwhm': 1.9080,
                            'frametype': 91,
                            'rms_of_fit': None,
                            'nstars_in_fit': None,
                            'astrometric_catalog': ' ',
                            'photometric_catalog': ' '
                        }

        self.test_frame1, created = Frame.objects.get_or_create(**frame_params)

        frame_params = {    'sitecode': 'W85',
                            'instrument': 'fl15',
                            'filter': 'w',
                            'filename': 'lsc1m005-fl15-20170307-0121-e91_ldac.fits',
                            'exptime': 120.0,
                            'midpoint': datetime(2017, 3, 8, 5, 6, 40),
                            'block': self.test_block,
                            'zeropoint': -99,
                            'zeropoint_err': -99,
                            'fwhm': 1.9080,
                            'frametype': 6,
                            'rms_of_fit': None,
                            'nstars_in_fit': None,
                            'astrometric_catalog': ' ',
                            'photometric_catalog': ' '
                        }

        self.test_frame2, created = Frame.objects.get_or_create(**frame_params)

    def test_update_SINGLE_frame_zeropoint(self):

        ast_cat_name = "2MASS"
        phot_cat_name = "UCAC4"
        fits_file = 'lsc1m005-fl15-20170307-0121-e91.fits'

        frame = update_frame_zeropoint(self.test_header, ast_cat_name, phot_cat_name, frame_filepath=fits_file, frame_type=self.test_frame1.frametype)

        self.assertEqual(frame.zeropoint, 29.6113857745)
        self.assertEqual(frame.zeropoint_err, 0.0414642608048)
        self.assertEqual(frame.rms_of_fit, 0.3)
        self.assertEqual(frame.nstars_in_fit, -4)
        self.assertEqual(frame.astrometric_catalog, '2MASS')
        self.assertEqual(frame.photometric_catalog, 'UCAC4')
        self.assertEqual(frame.fwhm, self.test_header['fwhm'])

    def test_update_BANZAI_LDAC_frame_zeropoint(self):

        ast_cat_name = "2MASS"
        phot_cat_name = "UCAC4"
        fits_file = 'lsc1m005-fl15-20170307-0121-e91_ldac.fits'

        frame = update_frame_zeropoint(self.test_header, ast_cat_name, phot_cat_name, frame_filepath=fits_file, frame_type=self.test_frame2.frametype)

        self.assertEqual(frame.zeropoint, 29.6113857745)
        self.assertEqual(frame.zeropoint_err, 0.0414642608048)
        self.assertEqual(frame.rms_of_fit, 0.3)
        self.assertEqual(frame.nstars_in_fit, -4)
        self.assertEqual(frame.astrometric_catalog, '2MASS')
        self.assertEqual(frame.photometric_catalog, 'UCAC4')
        self.assertEqual(frame.fwhm, self.test_header['fwhm'])

    def test_update_frame_zeropoint_full_path(self):
        fits_filepath = os.path.join(os.sep, 'data', 'eng', 'rocks', 'lsc1m005-fl15-20170307-0121-e91.fits')

        frame = update_frame_zeropoint(self.test_header, '2MASS', 'UCAC4', frame_filepath=fits_filepath, frame_type=self.test_frame1.frametype)

        self.assertEqual(self.test_frame1.pk, frame.pk)
        self.assertEqual(frame.zeropoint, 29.6113857745)

    def _make_swope_frames(self):
        """Two Blocks, each with a Swope frame called rccd1100.fits (Swope filenames
        repeat between nights). swope_test_frame.fits has REQNUM 24092022."""
        frames = {}
        for request_number in ('23092022', '24092022'):
            block = Block.objects.create(telclass='1m0', site='lco', body=self.body_with_provname,
                                         superblock=self.test_sblock, block_start=parse('2022-09-24 23:00'),
                                         block_end=parse('2022-09-25 10:00'), request_number=request_number,
                                         num_exposures=1, exp_length=60.0)
            frames[request_number] = Frame.objects.create(sitecode='304', filter='r', filename='rccd1100.fits',
                                                          block=block, midpoint=datetime(2022, 9, 25, 3),
                                                          frametype=Frame.SWOPE_RED_FRAMETYPE, zeropoint=-99)
        return frames

    def test_update_frame_zeropoint_swope_picks_block_from_header(self):
        frames = self._make_swope_frames()
        temp_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.addCleanup(shutil.rmtree, temp_dir)
        swope_filepath = os.path.join(temp_dir, 'rccd1100.fits')
        shutil.copyfile(os.path.join('photometrics', 'tests', 'swope_test_frame.fits'), swope_filepath)

        frame = update_frame_zeropoint(self.test_header, '2MASS', 'UCAC4', frame_filepath=swope_filepath, frame_type=Frame.SWOPE_RED_FRAMETYPE)

        self.assertEqual(frames['24092022'].pk, frame.pk)
        self.assertEqual(frame.zeropoint, 29.6113857745)
        frames['23092022'].refresh_from_db()
        self.assertEqual(frames['23092022'].zeropoint, -99)

    def test_update_frame_zeropoint_swope_bare_filename(self):
        # No file to read the header from, so the Frame is matched on filename alone
        frames = self._make_swope_frames()
        frames['23092022'].delete()

        frame = update_frame_zeropoint(self.test_header, '2MASS', 'UCAC4', frame_filepath='rccd1100.fits', frame_type=Frame.SWOPE_RED_FRAMETYPE)

        self.assertEqual(frames['24092022'].pk, frame.pk)
        self.assertEqual(frame.zeropoint, 29.6113857745)

    def test_update_frame_zeropoint_creates_NEOX_RED_frame(self):
        header = dict(self.test_header, wcs=None)
        fits_filepath = os.path.join(os.sep, 'data', 'eng', 'rocks', 'lsc1m005-fl15-20170307-0121-e92.fits')

        frame = update_frame_zeropoint(header, '2MASS', 'UCAC4', frame_filepath=fits_filepath, frame_type=Frame.NEOX_RED_FRAMETYPE)

        self.assertEqual(frame.filename, 'lsc1m005-fl15-20170307-0121-e92.fits')
        self.assertEqual(frame.frametype, Frame.NEOX_RED_FRAMETYPE)
        self.assertEqual(frame.block, self.test_block)
        self.assertEqual(frame.zeropoint, 29.6113857745)
        self.assertEqual(Frame.objects.filter(filename='lsc1m005-fl15-20170307-0121-e92.fits').count(), 1)


class MakeSEXTFileTest(FITSUnitTest):

    def setUp(self):

        # Hand-rolled WCS for pickling testing
        self.naxis_header = {'NAXIS1' : 4096, 'NAXIS2' : 4096, 'NAXIS' : 2}
        self.w = WCS(self.naxis_header)

        frame_params = {    'sitecode': 'V37',
                            'instrument': 'fl05',
                            'filter': 'w',
                            'filename': 'elp1m008-fl05-20160225-0100-e91.fits',
                            'exptime': 125.0,
                            'midpoint': datetime(2016, 2, 26, 3, 58, 46, 189000),
                            'block': None,
                            'zeropoint': 29.6113857745,
                            'zeropoint_err': 0.0414642608048,
                            'fwhm': 3.246,
                            'frametype': 0,
                            'rms_of_fit': None,
                            'nstars_in_fit': 10.0,
                            'wcs': self.w
                        }

        self.test_frame, created = Frame.objects.get_or_create(**frame_params)

        source_params = {   'frame': self.test_frame,
                            'obs_x': 2165.8260536,
                            'obs_y': 57.1152786081,
                            'obs_ra': 163.864883508,
                            'obs_dec': 39.0624181436,
                            'obs_mag': 21.4522571564,
                            'err_obs_ra': 0.0000143653990456,
                            'err_obs_dec': 0.0000414534439506,
                            'err_obs_mag': 0.0147576071322,
                            'background': 1712.08544922,
                            'major_axis': 1.71870410442,
                            'minor_axis': 1.58122706413,
                            'position_angle': -74.1212539673,
                            'ellipticity': 0.0799887776375,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 126.969825745,
                            'threshold': 59.2340202332
                        }
        self.test_cat_src, created = CatalogSources.objects.get_or_create(**source_params)

        frame_params = {    'sitecode': 'K92',
                            'instrument': 'kb76',
                            'filter': 'w',
                            'filename': 'cpt1m013-kb76-20160505-0205-e11.fits',
                            'exptime': 60.0,
                            'midpoint': datetime(2016, 5, 5, 20, 2, 29),
                            'block': None,
                            'zeropoint': 27.7305864552,
                            'zeropoint_err': 0.0776317342309,
                            'fwhm': 2.825,
                            'frametype': 0,
                            'rms_of_fit': None,
                            'nstars_in_fit': 3.0,
                            'wcs': self.w
                        }

        self.test_frame_2, created = Frame.objects.get_or_create(**frame_params)

        source_params = {   'frame': self.test_frame_2,
                            'obs_x': 886.244640655,
                            'obs_y': 18.2107121645,
                            'obs_ra': 218.143035602,
                            'obs_dec': 9.89449095608,
                            'obs_mag': 16.2081203461,
                            'err_obs_ra': 0.0000039612496427,
                            'err_obs_dec': 0.0000041685561005,
                            'err_obs_mag': 0.00291323265992,
                            'background': 169.387756348,
                            'major_axis': 1.67034721375,
                            'minor_axis': 1.67034721375,
                            'position_angle': -77.6206283569,
                            'ellipticity': 0.0477138161659,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 1086.3104248,
                            'threshold': 29.7845497131
                        }
        self.test_cat_src_2, created = CatalogSources.objects.get_or_create(**source_params)

        source_params = {   'frame': self.test_frame_2,
                            'obs_x': 886.244640655,
                            'obs_y': 4078.2107121645,
                            'obs_ra': 218.143035602,
                            'obs_dec': 9.89449095608,
                            'obs_mag': 16.2081203461,
                            'err_obs_ra': 0.0000039612496427,
                            'err_obs_dec': 0.0000041685561005,
                            'err_obs_mag': 0.00291323265992,
                            'background': 169.387756348,
                            'major_axis': 1.67034721375,
                            'minor_axis': 1.67034721375,
                            'position_angle': -77.6206283569,
                            'ellipticity': 0.0477138161659,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 1086.3104248,
                            'threshold': 29.7845497131
                        }
        self.test_cat_src_3, created = CatalogSources.objects.get_or_create(**source_params)

        source_params = {   'frame': self.test_frame_2,
                            'obs_x': 4086.244640655,
                            'obs_y': 178.2107121645,
                            'obs_ra': 218.143035602,
                            'obs_dec': 9.89449095608,
                            'obs_mag': 16.2081203461,
                            'err_obs_ra': 0.0000039612496427,
                            'err_obs_dec': 0.0000041685561005,
                            'err_obs_mag': 0.00291323265992,
                            'background': 169.387756348,
                            'major_axis': 1.67034721375,
                            'minor_axis': 1.67034721375,
                            'position_angle': -77.6206283569,
                            'ellipticity': 0.0477138161659,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 1086.3104248,
                            'threshold': 29.7845497131
                        }
        self.test_cat_src_4, created = CatalogSources.objects.get_or_create(**source_params)

        source_params = {   'frame': self.test_frame_2,
                            'obs_x': 708.002750723,
                            'obs_y': 1960.00075651,
                            'obs_ra': 218.164206491,
                            'obs_dec': 9.64089784636,
                            'obs_mag': 18.4867630005,
                            'err_obs_ra': 0.0000016381997233,
                            'err_obs_dec': 0.0000016349852456,
                            'err_obs_mag': 0.00311457808129,
                            'background': 43.1037330627,
                            'major_axis': 0.651648461819,
                            'minor_axis': 0.648237645626,
                            'position_angle': 7.21760177612,
                            'ellipticity': 0.00523412227631,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 4937.96289062,
                            'threshold': 28.2903823853
                        }
        self.test_cat_src_5, created = CatalogSources.objects.get_or_create(**source_params)

        # Hand-rolled WCS for pickling testing
        self.naxis_header2 = {'NAXIS1' : 1500, 'NAXIS2' : 2000, 'NAXIS' : 2}
        self.w2 = WCS(self.naxis_header2)

        frame_params = {    'sitecode': 'K92',
                            'instrument': 'kb76',
                            'filter': 'w',
                            'filename': 'ldac_test_catalog.fits',
                            'exptime': 115.0,
                            'midpoint': datetime(2016, 4, 28, 20, 11, 54),
                            'block': None,
                            'zeropoint': 27.7305864552,
                            'zeropoint_err': 0.0776317342309,
                            'fwhm': 2.886,
                            'frametype': 0,
                            'rms_of_fit': None,
                            'nstars_in_fit': 3.0,
                            'wcs': self.w2
                        }

        self.test_frame_3, created = Frame.objects.get_or_create(**frame_params)

        source_params = {   'frame': self.test_frame_3,
                            'obs_x': 886.244640655,
                            'obs_y': 18.2107121645,
                            'obs_ra': 218.143035602,
                            'obs_dec': 9.89449095608,
                            'obs_mag': 16.2081203461,
                            'err_obs_ra': 0.0000039612496427,
                            'err_obs_dec': 0.0000041685561005,
                            'err_obs_mag': 0.00291323265992,
                            'background': 169.387756348,
                            'major_axis': 1.67034721375,
                            'minor_axis': 1.67034721375,
                            'position_angle': -77.6206283569,
                            'ellipticity': 0.0477138161659,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 1086.3104248,
                            'threshold': 29.7845497131
                        }
        self.test_cat_src_6, created = CatalogSources.objects.get_or_create(**source_params)

        source_params = {   'frame': self.test_frame_3,
                            'obs_x': 886.244640655,
                            'obs_y': 1078.2107121645,
                            'obs_ra': 218.143035602,
                            'obs_dec': 9.89449095608,
                            'obs_mag': 16.2081203461,
                            'err_obs_ra': 0.0000039612496427,
                            'err_obs_dec': 0.0000041685561005,
                            'err_obs_mag': 0.00291323265992,
                            'background': 169.387756348,
                            'major_axis': 1.67034721375,
                            'minor_axis': 1.67034721375,
                            'position_angle': -77.6206283569,
                            'ellipticity': 0.0477138161659,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 1086.3104248,
                            'threshold': 29.7845497131
                        }
        self.test_cat_src_7, created = CatalogSources.objects.get_or_create(**source_params)

        source_params = {   'frame': self.test_frame_3,
                            'obs_x': 1086.244640655,
                            'obs_y': 178.2107121645,
                            'obs_ra': 218.143035602,
                            'obs_dec': 9.89449095608,
                            'obs_mag': 16.2081203461,
                            'err_obs_ra': 0.0000039612496427,
                            'err_obs_dec': 0.0000041685561005,
                            'err_obs_mag': 0.00291323265992,
                            'background': 169.387756348,
                            'major_axis': 1.67034721375,
                            'minor_axis': 1.67034721375,
                            'position_angle': -77.6206283569,
                            'ellipticity': 0.0477138161659,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 1086.3104248,
                            'threshold': 29.7845497131
                        }
        self.test_cat_src_8, created = CatalogSources.objects.get_or_create(**source_params)

        source_params = {   'frame': self.test_frame_3,
                            'obs_x': 708.002750723,
                            'obs_y': 1960.00075651,
                            'obs_ra': 218.164206491,
                            'obs_dec': 9.64089784636,
                            'obs_mag': 18.4867630005,
                            'err_obs_ra': 0.0000016381997233,
                            'err_obs_dec': 0.0000016349852456,
                            'err_obs_mag': 0.00311457808129,
                            'background': 43.1037330627,
                            'major_axis': 0.651648461819,
                            'minor_axis': 0.648237645626,
                            'position_angle': 7.21760177612,
                            'ellipticity': 0.00523412227631,
                            'aperture_size': 3,
                            'flags': 0,
                            'flux_max': 4937.96289062,
                            'threshold': 28.2903823853
                        }
        self.test_cat_src_9, created = CatalogSources.objects.get_or_create(**source_params)

    def test_dictionary_creation(self):

        test_dict = {   'number': 1,
                        'obs_x': 2165.826,
                        'obs_y': 57.115,
                        'obs_mag': 21.4523,
                        'theta': -74.1,
                        'elongation': 1.087,
                        'fwhm': 3.30,
                        'flags': 0,
                        'deltamu': 0.828,
                        'flux': 1835.1,
                        'area': 8.5378,
                        'ra': 163.86488,
                        'dec': 39.06242
                    }

        num_iter = 1

        sext_params = make_sext_dict(self.test_cat_src, num_iter)

        self.assertEqual(sext_params['number'], test_dict['number'])
        self.assertAlmostEqual(sext_params['obs_x'], test_dict['obs_x'], 3)
        self.assertAlmostEqual(sext_params['obs_y'], test_dict['obs_y'], 3)
        self.assertAlmostEqual(sext_params['obs_mag'], test_dict['obs_mag'], 4)
        self.assertAlmostEqual(sext_params['theta'], test_dict['theta'], 1)
        self.assertAlmostEqual(sext_params['elongation'], test_dict['elongation'], 3)
        self.assertAlmostEqual(sext_params['fwhm'], test_dict['fwhm'], 2)
        self.assertEqual(sext_params['flags'], test_dict['flags'])
        self.assertAlmostEqual(sext_params['deltamu'], test_dict['deltamu'], 3)
        self.assertAlmostEqual(sext_params['flux'], test_dict['flux'], 1)
        self.assertAlmostEqual(sext_params['area'], test_dict['area'], 4)
        self.assertAlmostEqual(sext_params['ra'], test_dict['ra'], 5)
        self.assertAlmostEqual(sext_params['dec'], test_dict['dec'], 5)

    def test_line_creation(self):

        test_dict = {   'number': 1,
                        'obs_x': 106.118,
                        'obs_y': 18.611,
                        'obs_mag': 17.1818,
                        'theta': -79.4,
                        'elongation': 1.076,
                        'fwhm': 3.63,
                        'flags': 0,
                        'deltamu': 2.624,
                        'flux': 11228.2,
                        'area': 10.3126,
                        'ra': 86.86805,
                        'dec': -27.57513
                    }

        test_line = '         1    106.118     18.611  17.1818  -79.4       1.076      3.63   0  2.62        11228.2    10  86.86805 -27.57513'

        sext_line = make_sext_file_line(test_dict)

        self.assertEqual(sext_line, test_line)

    def test_multiple_sources_sext_dict_trimmed(self):

        test_dict_first = { 'number': 1,
                            'obs_x': 708.003,
                            'obs_y': 1960.001,
                            'obs_mag': 18.4868,
                            'theta': 7.218,
                            'elongation': 1.005,
                            'fwhm': 1.30,
                            'flags': 0,
                            'deltamu': 5.605,
                            'flux': 4983.4,
                            'area': 1.3271,
                            'ra': 218.16421,
                            'dec': 9.64090
                         }

        cat_ldacfilename = os.path.join(os.path.sep, 'tmp', 'tmp_neox_2016GS2', 'cpt1m013-kb76-20160505-0205-e11_ldac.fits')
        catalog_type = 'FITS_LDAC'

        sext_dict_list, fits_filename = make_sext_dict_list(cat_ldacfilename, catalog_type)

        self.assertEqual(len(sext_dict_list), 1)

        self.assertEqual(sext_dict_list[0]['number'], test_dict_first['number'])
        self.assertAlmostEqual(sext_dict_list[0]['obs_x'], test_dict_first['obs_x'], 3)
        self.assertAlmostEqual(sext_dict_list[0]['obs_y'], test_dict_first['obs_y'], 3)
        self.assertAlmostEqual(sext_dict_list[0]['obs_mag'], test_dict_first['obs_mag'], 4)
        self.assertAlmostEqual(sext_dict_list[0]['theta'], test_dict_first['theta'], 1)
        self.assertAlmostEqual(sext_dict_list[0]['elongation'], test_dict_first['elongation'], 3)
        self.assertAlmostEqual(sext_dict_list[0]['fwhm'], test_dict_first['fwhm'], 2)
        self.assertEqual(sext_dict_list[0]['flags'], test_dict_first['flags'])
        self.assertAlmostEqual(sext_dict_list[0]['deltamu'], test_dict_first['deltamu'], 3)
        self.assertAlmostEqual(sext_dict_list[0]['flux'], test_dict_first['flux'], 1)
        self.assertAlmostEqual(sext_dict_list[0]['area'], test_dict_first['area'], 4)
        self.assertAlmostEqual(sext_dict_list[0]['ra'], test_dict_first['ra'], 5)
        self.assertAlmostEqual(sext_dict_list[0]['dec'], test_dict_first['dec'], 5)

    def test_multiple_sources_sext_dict_untrimmed(self):

        test_dict_first = { 'number': 1,
                            'obs_x': 886.245,
                            'obs_y': 18.211,
                            'obs_mag': 16.2081,
                            'theta': -77.62,
                            'elongation': 1.00,
                            'fwhm': 3.34,
                            'flags': 0,
                            'deltamu': 3.9049,
                            'flux': 40643.1,
                            'area': 8.7652,
                            'ra': 218.14304,
                            'dec': 9.89449
                          }

        test_dict_middle1 = { 'number': 2,
                              'obs_x': 886.245,
                              'obs_y': 1078.211,
                              'obs_mag': 16.2081,
                              'theta': -77.62,
                              'elongation': 1.00,
                              'fwhm': 3.34,
                              'flags': 0,
                              'deltamu': 3.9049,
                              'flux': 40643.1,
                              'area': 8.7652,
                              'ra': 218.14304,
                              'dec': 9.89449
                           }

        test_dict_middle2 = { 'number': 3,
                              'obs_x': 1086.245,
                              'obs_y': 178.211,
                              'obs_mag': 16.2081,
                              'theta': -77.62,
                              'elongation': 1.00,
                              'fwhm': 3.34,
                              'flags': 0,
                              'deltamu': 3.9049,
                              'flux': 40643.1,
                              'area': 8.7652,
                              'ra': 218.14304,
                              'dec': 9.89449
                           }

        test_dict_last = {  'number': 4,
                            'obs_x': 708.003,
                            'obs_y': 1960.001,
                            'obs_mag': 18.4868,
                            'theta': 7.218,
                            'elongation': 1.005,
                            'fwhm': 1.30,
                            'flags': 0,
                            'deltamu': 5.605,
                            'flux': 4983.4,
                            'area': 1.3271,
                            'ra': 218.16421,
                            'dec': 9.64090
                         }

        cat_ldacfilename = os.path.join(os.path.sep, 'photometrics', 'tests', 'ldac_test_catalog.fits')
        catalog_type = 'FITS_LDAC'

        sext_dict_list, fits_filename = make_sext_dict_list(cat_ldacfilename, catalog_type)

        self.assertEqual(len(sext_dict_list), 4)

        self.assertEqual(sext_dict_list[0]['number'], test_dict_first['number'])
        self.assertAlmostEqual(sext_dict_list[0]['obs_x'], test_dict_first['obs_x'], 3)
        self.assertAlmostEqual(sext_dict_list[0]['obs_y'], test_dict_first['obs_y'], 3)
        self.assertAlmostEqual(sext_dict_list[0]['obs_mag'], test_dict_first['obs_mag'], 4)
        self.assertAlmostEqual(sext_dict_list[0]['theta'], test_dict_first['theta'], 1)
        self.assertAlmostEqual(sext_dict_list[0]['elongation'], test_dict_first['elongation'], 3)
        self.assertAlmostEqual(sext_dict_list[0]['fwhm'], test_dict_first['fwhm'], 2)
        self.assertEqual(sext_dict_list[0]['flags'], test_dict_first['flags'])
        self.assertAlmostEqual(sext_dict_list[0]['deltamu'], test_dict_first['deltamu'], 3)
        self.assertAlmostEqual(sext_dict_list[0]['flux'], test_dict_first['flux'], 1)
        self.assertAlmostEqual(sext_dict_list[0]['area'], test_dict_first['area'], 4)
        self.assertAlmostEqual(sext_dict_list[0]['ra'], test_dict_first['ra'], 5)
        self.assertAlmostEqual(sext_dict_list[0]['dec'], test_dict_first['dec'], 5)

        self.assertEqual(sext_dict_list[1]['number'], test_dict_middle1['number'])
        self.assertAlmostEqual(sext_dict_list[1]['obs_x'], test_dict_middle1['obs_x'], 3)
        self.assertAlmostEqual(sext_dict_list[1]['obs_y'], test_dict_middle1['obs_y'], 3)
        self.assertAlmostEqual(sext_dict_list[1]['obs_mag'], test_dict_middle1['obs_mag'], 4)
        self.assertAlmostEqual(sext_dict_list[1]['theta'], test_dict_middle1['theta'], 1)
        self.assertAlmostEqual(sext_dict_list[1]['elongation'], test_dict_middle1['elongation'], 3)
        self.assertAlmostEqual(sext_dict_list[1]['fwhm'], test_dict_middle1['fwhm'], 2)
        self.assertEqual(sext_dict_list[1]['flags'], test_dict_middle1['flags'])
        self.assertAlmostEqual(sext_dict_list[1]['deltamu'], test_dict_middle1['deltamu'], 3)
        self.assertAlmostEqual(sext_dict_list[1]['flux'], test_dict_middle1['flux'], 1)
        self.assertAlmostEqual(sext_dict_list[1]['area'], test_dict_middle1['area'], 4)
        self.assertAlmostEqual(sext_dict_list[1]['ra'], test_dict_middle1['ra'], 5)
        self.assertAlmostEqual(sext_dict_list[1]['dec'], test_dict_middle1['dec'], 5)

        self.assertEqual(sext_dict_list[2]['number'], test_dict_middle2['number'])
        self.assertAlmostEqual(sext_dict_list[2]['obs_x'], test_dict_middle2['obs_x'], 3)
        self.assertAlmostEqual(sext_dict_list[2]['obs_y'], test_dict_middle2['obs_y'], 3)
        self.assertAlmostEqual(sext_dict_list[2]['obs_mag'], test_dict_middle2['obs_mag'], 4)
        self.assertAlmostEqual(sext_dict_list[2]['theta'], test_dict_middle2['theta'], 1)
        self.assertAlmostEqual(sext_dict_list[2]['elongation'], test_dict_middle2['elongation'], 3)
        self.assertAlmostEqual(sext_dict_list[2]['fwhm'], test_dict_middle2['fwhm'], 2)
        self.assertEqual(sext_dict_list[2]['flags'], test_dict_middle2['flags'])
        self.assertAlmostEqual(sext_dict_list[2]['deltamu'], test_dict_middle2['deltamu'], 3)
        self.assertAlmostEqual(sext_dict_list[2]['flux'], test_dict_middle2['flux'], 1)
        self.assertAlmostEqual(sext_dict_list[2]['area'], test_dict_middle2['area'], 4)
        self.assertAlmostEqual(sext_dict_list[2]['ra'], test_dict_middle2['ra'], 5)
        self.assertAlmostEqual(sext_dict_list[2]['dec'], test_dict_middle2['dec'], 5)

        self.assertEqual(sext_dict_list[-1]['number'], test_dict_last['number'])
        self.assertAlmostEqual(sext_dict_list[-1]['obs_x'], test_dict_last['obs_x'], 3)
        self.assertAlmostEqual(sext_dict_list[-1]['obs_y'], test_dict_last['obs_y'], 3)
        self.assertAlmostEqual(sext_dict_list[-1]['obs_mag'], test_dict_last['obs_mag'], 4)
        self.assertAlmostEqual(sext_dict_list[-1]['theta'], test_dict_last['theta'], 1)
        self.assertAlmostEqual(sext_dict_list[-1]['elongation'], test_dict_last['elongation'], 3)
        self.assertAlmostEqual(sext_dict_list[-1]['fwhm'], test_dict_last['fwhm'], 2)
        self.assertEqual(sext_dict_list[-1]['flags'], test_dict_last['flags'])
        self.assertAlmostEqual(sext_dict_list[-1]['deltamu'], test_dict_last['deltamu'], 3)
        self.assertAlmostEqual(sext_dict_list[-1]['flux'], test_dict_last['flux'], 1)
        self.assertAlmostEqual(sext_dict_list[-1]['area'], test_dict_last['area'], 4)
        self.assertAlmostEqual(sext_dict_list[-1]['ra'], test_dict_last['ra'], 5)
        self.assertAlmostEqual(sext_dict_list[-1]['dec'], test_dict_last['dec'], 5)

    def test_make_sext_line_list(self):

        test_dict_list = [{  'number': 405,
                            'obs_x': 5.959,
                            'obs_y': 800.006,
                            'obs_mag': 20.7902,
                            'theta': -89.1,
                            'elongation': 1.070,
                            'fwhm': 0.63,
                            'flags': 0,
                            'deltamu': 2.82,
                            'flux': 597.2,
                            'area': 0,
                            'ra': 218.25847,
                            'dec': 9.79143
                          },
                          {  'number': 456,
                            'obs_x': 2017.041,
                            'obs_y': 655.951,
                            'obs_mag': 20.1782,
                            'theta': 80.4,
                            'elongation': 1.006,
                            'fwhm': 1.30,
                            'flags': 0,
                            'deltamu': 3.91,
                            'flux': 1049.4,
                            'area': 1,
                            'ra': 217.99272,
                            'dec': 9.81255
                          }]

        test_line_list = ['       405      5.959    800.006  20.7902  -89.1       1.070      0.63   0  2.82          597.2     0 218.25847   9.79143', '       456   2017.041    655.951  20.1782   80.4       1.006      1.30   0  3.91         1049.4     1 217.99272   9.81255']

        sext_line_list = make_sext_line_list(test_dict_list)

        self.assertEqual(len(sext_line_list), 2)
        self.assertEqual(sext_line_list[0], test_line_list[0])
        self.assertEqual(sext_line_list[-1], test_line_list[1])


class TestDetermineImageForCatalog(TestCase):

    def setUp(self):
        pass

    def test_ql_ldac_no_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e11.fits'
        expected_filepath = 'lsc1m005-fl15-20171109-0139-e11.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('lsc1m005-fl15-20171109-0139-e11_ldac.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_red_ldac_no_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e91.fits'
        expected_filepath = 'lsc1m005-fl15-20171109-0139-e91.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('lsc1m005-fl15-20171109-0139-e91_ldac.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_ql_ldac_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e11.fits'
        expected_filepath = '/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e11.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e11_ldac.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_red_ldac_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e91.fits'
        expected_filepath = '/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e91.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e91_ldac.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_ql_cat_no_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e11.fits'
        expected_filepath = 'lsc1m005-fl15-20171109-0139-e11.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('lsc1m005-fl15-20171109-0139-e11_cat.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_red_cat_no_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e91.fits'
        expected_filepath = 'lsc1m005-fl15-20171109-0139-e91.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('lsc1m005-fl15-20171109-0139-e91_cat.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_ql_cat_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e11.fits'
        expected_filepath = '/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e11.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e11_cat.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_red_cat_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e91.fits'
        expected_filepath = '/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e91.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e91_cat.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_ql_no_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e11.fits'
        expected_filepath = 'lsc1m005-fl15-20171109-0139-e11.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('lsc1m005-fl15-20171109-0139-e11.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_red_no_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e91.fits'
        expected_filepath = 'lsc1m005-fl15-20171109-0139-e91.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('lsc1m005-fl15-20171109-0139-e91.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_ql_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e11.fits'
        expected_filepath = '/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e11.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e11.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_red_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e91.fits'
        expected_filepath = '/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e91.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e91.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_ql_gaia_ldac_no_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e11.fits'
        expected_filepath = 'lsc1m005-fl15-20171109-0139-e11.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('lsc1m005-fl15-20171109-0139-e12_ldac.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_red_gaia_ldac_no_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e91.fits'
        expected_filepath = 'lsc1m005-fl15-20171109-0139-e91.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('lsc1m005-fl15-20171109-0139-e92_ldac.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_ql_gaia_ldac_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e11.fits'
        expected_filepath = '/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e11.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e12_ldac.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)

    def test_red_gaia_ldac_path(self):
        expected_filename = 'lsc1m005-fl15-20171109-0139-e91.fits'
        expected_filepath = '/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e91.fits'

        fits_filename, fits_filepath = determine_image_for_catalog('/apophis/eng/rocks/20171109/lsc1m005-fl15-20171109-0139-e92_ldac.fits')

        self.assertEqual(expected_filename, fits_filename)
        self.assertEqual(expected_filepath, fits_filepath)


class TestSanitizeObjectName(TestCase):

    def test_none(self):
        expected_obj_name = None

        object_name = sanitize_object_name(None)

        self.assertEqual(expected_obj_name, object_name)

    def test_nonstring(self):
        expected_obj_name = None

        object_name = sanitize_object_name(12345)

        self.assertEqual(expected_obj_name, object_name)

    def test_numpy_string(self):
        expected_obj_name = '2016WW2'

        name_array = array(['(2016 WW2)'])
        object_name = sanitize_object_name(name_array[0])

        self.assertEqual(expected_obj_name, object_name)

    def test_regular_asteroid(self):
        expected_obj_name = '12345'

        object_name = sanitize_object_name('12345')

        self.assertEqual(expected_obj_name, object_name)

    def test_asteroid_with_space(self):
        expected_obj_name = '2020BR10'

        object_name = sanitize_object_name('2020 BR10')

        self.assertEqual(expected_obj_name, object_name)

    def test_asteroid_with_two_desigs(self):
        expected_obj_name = '85989_1999JD6'

        object_name = sanitize_object_name('85989 (1999 JD6)')

        self.assertEqual(expected_obj_name, object_name)

    def test_asteroid_with_two_desigs_and_extra_space(self):
        expected_obj_name = '85989_1999JD6'

        object_name = sanitize_object_name('85989  (1999 JD6)')

        self.assertEqual(expected_obj_name, object_name)

    def test_asteroid_with_brackets(self):
        expected_obj_name = '123456'

        object_name = sanitize_object_name('(123456)')

        self.assertEqual(expected_obj_name, object_name)

    def test_comet_periodic(self):
        expected_obj_name = '46P'

        object_name = sanitize_object_name('46/P')

        self.assertEqual(expected_obj_name, object_name)

    def test_comet_nonperiodic(self):
        expected_obj_name = 'C_2019Y4'

        object_name = sanitize_object_name('C/2019 Y4')

        self.assertEqual(expected_obj_name, object_name)

    def test_comet_whitespace(self):
        expected_obj_name = 'C_2019Y4'

        object_name = sanitize_object_name('  C/2019 Y4 ')

        self.assertEqual(expected_obj_name, object_name)

    def test_unnumbered_comet_with_longname(self):
        name = 'Machholz-Fujikawa-Iwamo (C/2018 V1'
        expected_name = 'Machholz_Fujikawa_Iwamo_C_2018V1'

        new_name = sanitize_object_name(name)

        self.assertEqual(expected_name, new_name)

    def test_staticsource_names(self):
        expected_obj_names = ['agk81d266', 'bd25d4655', 'cd_34d241', 'eg21', 'feige110', 'g138_31', 'g191_b2b', 'gd108', 'grw70d5824',
            'hd49798', 'hd60753', 'hilt600', 'hr153', 'hr1544', 'hz2', 'hz21', 'lb227', 'lds749b', 'ltt1020', 'ngc7293']

        statsrc_names = ['AGK+81d266', 'BD+25d4655', 'CD-34d241', 'EG21', 'Feige110', 'G138-31', 'G191-B2B', 'GD108', 'GRW+70d5824',
            'HD 49798', 'HD60753', 'HILT600', 'HR153', 'HR1544', 'HZ2', 'HZ21', 'LB227', 'LDS749B', 'LTT1020', 'NGC 7293']

        for i,stat_src in enumerate(statsrc_names):
            object_name = sanitize_object_name(stat_src)
            self.assertEqual(expected_obj_names[i], object_name.lower())

    def test_horizons_names(self):
        expected_obj_names = ['2016WW2', '5604_1992FE', 'PANSTARRS_C_2017D5', '66391_Moshup_1999KW4', 'PANSTARRS_C_2015ER61',
            'Lemmon_C_2017S7', 'ATLAS_C_2017M4', '11Parthenope', '328P_LONEOS_Tucker', 'A_2018V3', '155P_Shoemaker3',
            '29P_Schwassmann_Wachmann1', 'Groeller_P_2019V2', 'Pruyne_P_2019X1', '4581_Asclepius_1989FC', '289P_Blanpain',
            '469219_Kamo`oalewa_2016HO3', '2100_Ra_Shalom_1978RA', 'NEOWISE_C_2016U1']

        horizons_names = ['(2016 WW2)',
                          '5604 (1992 FE)',
                          'PANSTARRS (C/2017 D5)',
                          '66391 Moshup (1999 KW4)',
                          'PANSTARRS (C/2015 ER61)',
                          'Lemmon (C/2017 S7)',
                          'ATLAS (C/2017 M4)',
                          '11 Parthenope',
                          '328P/LONEOS-Tucker',
                          'A/2018 V3',
                          '155P/Shoemaker 3',
                          '29P/Schwassmann-Wachmann 1',
                          'Groeller (P/2019 V2)',
                          'Pruyne (P/2019 X1)',
                          '4581 Asclepius (1989 FC)',
                          '289P/Blanpain',
                          '469219 Kamo`oalewa (2016 HO3)',
                          '2100 Ra-Shalom (1978 RA)',
                          'NEOWISE (C/2016 U1)']

        for i, name in enumerate(horizons_names):
            object_name = sanitize_object_name(name)
            self.assertEqual(expected_obj_names[i], object_name)


class TestMakeObjectDirectory(ExternalCodeUnitTest):

    def __init__(self, *args, **kwargs):
        super(TestMakeObjectDirectory, self).__init__(*args, **kwargs)

        self.test_filepath = os.path.join(self.test_dir, 'lsc1m004-fa03-20200212-0088-e91.fits')

    def tearDown(self):
        remove = True
        if remove:
            try:
                files_to_remove = glob(os.path.join(self.test_dir, '*'))
                for file_to_rm in files_to_remove:
                    os.rmdir(file_to_rm)
            except OSError:
                print("Error removing directories in temporary test directory", self.test_dir)
            try:
                os.rmdir(self.test_dir)
                if self.debug_print:
                    print("Removed", self.test_dir)
            except OSError:
                print("Error removing temporary test directory", self.test_dir)

    def test_regular_object_noblock(self):
        object_name = 'N999q0q'
        expected_object_dir = os.path.join(self.test_dir, object_name, '')

        object_dir = make_object_directory(self.test_filepath, object_name, '')

        self.assertEqual(expected_object_dir, object_dir)

    def test_regular_object(self):
        object_name = 'N999q0q'
        block_id = '12345'
        expected_object_dir = os.path.join(self.test_dir, object_name+'_'+block_id, '')

        object_dir = make_object_directory(self.test_filepath, object_name, block_id)

        self.assertEqual(expected_object_dir, object_dir)

    def test_object_with_space(self):
        object_name = '2020 BR10'
        block_id = '12345'
        expected_object_dir = os.path.join(self.test_dir, object_name.replace(' ', '')+'_'+block_id, '')

        object_dir = make_object_directory(self.test_filepath, object_name, block_id)

        self.assertEqual(expected_object_dir, object_dir)

    def test_comet(self):
        object_name = 'C/2019 Y4'
        block_id = '12345'
        new_object_name = object_name.replace(' ', '').replace('/', '_')
        expected_object_dir = os.path.join(self.test_dir, new_object_name+'_'+block_id, '')

        object_dir = make_object_directory(self.test_filepath, object_name, block_id)

        self.assertEqual(expected_object_dir, object_dir)


class TestFunpackFITSFile(ExternalCodeUnitTest):

    def setUp(self):
        #
        # setUp is called once before each test
        #
        super(TestFunpackFITSFile, self).setUp()

        self.testfits_dir = os.path.abspath(os.path.join('photometrics', 'tests'))
        self.test_fz_file = os.path.abspath(os.path.join(self.testfits_dir, 'banzai_test_frame.fits.fz'))
        shutil.copy(self.test_fz_file, self.test_dir)
        self.test_fz_file = os.path.abspath(os.path.join(self.test_dir, os.path.basename(self.test_fz_file)))

    def tearDown(self):
        #
        # tearDown is called once after each test
        #
        super(TestFunpackFITSFile, self).tearDown()

    def test_single_hdu(self):
        expected_name = self.test_fz_file.replace('.fz', '')
        expected_nhdu = 1

        funpack_fits_file(self.test_fz_file)

        self.assertTrue(os.path.exists(self.test_fz_file))
        self.assertTrue(os.path.exists(expected_name))

        hdulist = fits.open(expected_name)
        self.assertEqual(expected_nhdu, len(hdulist))

    def test_multihdu(self):
        expected_name = self.test_fz_file.replace('.fz', '')
        expected_nhdu = 3 # Should be 4 with additional ImageHDU but this example is old and has no ERR extension
        expected_hdu_types = [  'PrimaryHDU',
                                'BinTableHDU',
                                'ImageHDU',
                             ]
        expected_hdu_names = [  'SCI',
                                'CAT',
                                'BPM',
                             ]

        funpack_fits_file(self.test_fz_file, all_hdus=True)

        self.assertTrue(os.path.exists(self.test_fz_file))
        self.assertTrue(os.path.exists(expected_name))

        hdulist = fits.open(expected_name)
        self.assertEqual(expected_nhdu, len(hdulist))
        for index, hdu in enumerate(hdulist):
            hdu_type = hdu._summary()[2]
            self.assertEqual(expected_hdu_types[index], hdu_type, f"Mismatch in index {index}: {expected_hdu_types[index]} not equal to {hdu_type}")
            self.assertEqual(expected_hdu_names[index], hdu.name)


class TestDetermineFWHM(FITSUnitTest):

    def setUp(self):
        super(TestDetermineFWHM, self).setUp()

        self.test_table = Table(names=('major_axis', 'minor_axis', 'flags', 'fwhm'), dtype=('f4', 'f4', 'i2', 'f4'))
        self.test_table.add_row([2.0, 2.0, 0, 4])
        self.test_table.add_row([2.0, 2.0, 1, 4])
        self.test_table.add_row([1.75, 1.9, 0, 3.5])
        self.test_table.add_row([np.nan, np.nan, 0, np.nan])

        self.test_header = {'pixel_scale' : 0.389}

    def test_fwhm_column(self):
        expected_fwhm = 3.75 * self.test_header['pixel_scale']

        fwhm = determine_fwhm(self.test_header, self.test_table)

        assert_allclose(expected_fwhm, fwhm, rtol=self.rtol)

    def test_nofwhm_column(self):
        expected_fwhm = 4.5054073 * self.test_header['pixel_scale']

        del self.test_table['fwhm']

        fwhm = determine_fwhm(self.test_header, self.test_table)

        assert_allclose(expected_fwhm, fwhm, rtol=self.rtol)

    def test_nofwhm_or_majaxis_column(self):
        expected_fwhm = None

        del self.test_table['fwhm']
        del self.test_table['major_axis']

        fwhm = determine_fwhm(self.test_header, self.test_table)

        self.assertEqual(expected_fwhm, fwhm)

    def test_nofwhm_or_minaxis_column(self):
        expected_fwhm = None

        del self.test_table['fwhm']
        del self.test_table['minor_axis']

        fwhm = determine_fwhm(self.test_header, self.test_table)

        self.assertEqual(expected_fwhm, fwhm)

    def test_fwhm_photpipe(self):
        header, table = extract_catalog(self.test_photpipefilename)
        expected_fwhm = 3.335374522

        fwhm = determine_fwhm(header, table)

        assert_allclose(expected_fwhm, fwhm, rtol=self.rtol)


class TestMakeSourceMeasurementsFromTable(ExternalCodeUnitTest):

    def setUp(self):

        super(TestMakeSourceMeasurementsFromTable, self).setUp()
        self.test_table = Table(names=( 'path to frame', 'times', 'filters', 'RA', 'DEC',
                                        'xcenter', 'ycenter', 'aperture sum',
                                        'aperture sum err', 'FWHM', 'ZP', 'ZP_sig',
                                        'mag', 'magerr', 'aperture radius'),
                                        dtype=('U65', 'U26', 'U2', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8', 'f8' )
                                      )
        #                                               path_to_frame                                  times                  filters RA DEC  x/ycenter   apersum apsum_err,fwhm,ZP, ZPerr, mag   magerr, ap rad
        self.test_table.add_row([os.path.join(self.test_dir, 'coj2m002-ep07-20240610-0093-e93.fits'), '2024-06-10 11:17:10.0', 'rp', 69, -42,  512.5, 512.5, 1234.0, 12.0, 1.23, 23.70, 0.03, 18.701, 0.004, 3.0])
        self.test_table.add_row([os.path.join(self.test_dir, 'coj2m002-ep07-20240610-0094-e93.fits'), '2024-06-10 11:19:09.9', 'rp', 69, -42,  515.2, 515.2, 1245.0, 13.0, 1.21, 23.72, 0.03, 18.698, 0.003, 3.0])

        # Create test body
        params = {
                     'provisional_name': None,
                     'provisional_packed': None,
                     'name': '65803',
                     'origin': 'N',
                     'source_type': 'N',
                     'source_subtype_1': 'N3',
                     'source_subtype_2': 'PH',
                     'elements_type': 'MPC_MINOR_PLANET',
                     'active': True,
                     'fast_moving': False,
                     'epochofel': datetime(2024, 3, 31, 0, 0),
                     'orbit_rms': 0.71,
                     'orbinc': 3.41422,
                     'longascnode': 72.98677,
                     'argofperih': 319.59164,
                     'eccentricity': 0.3832302,
                     'meandist': 1.6426815,
                     'meananom': 246.30743,
                     'abs_mag': 18.11,
                     'slope': 0.15,
                     'discovery_date': datetime(1996, 4, 11, 0, 0),
                     'num_obs': 5304,
                     'arc_length': 9923.0,
                     'not_seen': 359.8285771261227,
                     'updated': True,
                     'ingest': datetime(2018, 8, 14, 17, 45, 42),
                     'update_time': datetime(2024, 9, 4, 19, 53, 20, 409283),
                     'analysis_status': 0,
                     'as_updated': None}

        self.test_body, created = Body.objects.get_or_create(**params)

        # Create test proposal
        neo_proposal_params = { 'code'  : 'LCO2024A-999',
                                'title' : 'LCOGT NEO Follow-up Network'
                              }
        self.neo_proposal, created = Proposal.objects.get_or_create(**neo_proposal_params)

        # Create test superblock and block
        sblock_params = {
                         'body'     : self.test_body,
                         'proposal' : self.neo_proposal,
                         'groupid'  : self.test_body.current_name() + '_COJ-20240610',
                         'block_start' : '2024-06-10 10:05:00',
                         'block_end'   : '2024-06-10 19:22:36',
                         'tracking_number' : '0000123456',
                         'active'   : False
                       }
        self.test_sblock = SuperBlock.objects.create(**sblock_params)
        block_params = { 'telclass' : '2m0',
                         'site'     : 'coj',
                         'body'     : self.test_body,
                         'superblock' : self.test_sblock,
                         'block_start' : '2024-06-10 10:05:00',
                         'block_end'   : '2024-06-10 19:22:36',
                         'request_number' : '0009123456',
                         'num_exposures' : 6,
                         'exp_length' : 120.0,
                         'active'   : False
                       }
        self.test_block = Block.objects.create(**block_params)

        # Create test Frames from rows of table
        frame_params = {    'sitecode': 'E10',
                            'instrument': 'ep07',
                            'filter': 'rp',
                            'filename': None,
                            'exptime': 120.0,
                            'midpoint': datetime(2017, 3, 8, 5, 6, 40),
                            'block': self.test_block,
                            'zeropoint': -99,
                            'zeropoint_err': -99,
                            'fwhm': 1.9080,
                            'frametype': Frame.NEOX_RED_FRAMETYPE,
                            'rms_of_fit': None,
                            'nstars_in_fit': None,
                            'astrometric_catalog': 'GAIA-DR2',
                            'photometric_catalog': ' '
                        }
        self.test_frames = []
        for row in self.test_table:
            for frametype in [Frame.NEOX_RED_FRAMETYPE, Frame.NEOX_SUB_FRAMETYPE]:
                frame_params['filename'] = os.path.basename(row['path to frame']).replace('e93', f'e{frametype}')
                frame_params['filter'] = row['filters']
                frame_params['midpoint'] = row['times']
                frame_params['zeropoint'] = row['ZP']
                frame_params['zeropoint_err'] = row['ZP_sig']
                frame_params['fwhm'] = row['FWHM']
                frame_params['frametype'] = frametype

                self.test_frame, created = Frame.objects.get_or_create(**frame_params)
                self.test_frames.append(self.test_frame)

        self.debug_print = False

        self.remove = True

    def test_object_setup(self):
        self.assertEqual(1, Body.objects.count())
        self.assertEqual(1, SuperBlock.objects.count())
        self.assertEqual(1, Block.objects.count())
        frames = Frame.objects.all()
        self.assertEqual(4, frames.count())
        self.assertEqual(2, frames.filter(frametype=Frame.NEOX_RED_FRAMETYPE).count())
        self.assertEqual(2, frames.filter(frametype=Frame.NEOX_SUB_FRAMETYPE).count())
        self.assertEqual(0, SourceMeasurement.objects.count())

    def test_num_creation(self):
        expected_num = 2

        num_created = make_source_measurements_from_table(self.test_table)
        sms = SourceMeasurement.objects.all()


        self.assertEqual(expected_num, num_created)
        self.assertEqual(expected_num, sms.count())
        for sm in sms:
            self.assertEqual(self.test_body, sm.body)
            self.assertIn(sm.frame, self.test_frames)
            self.assertEqual(self.test_frames[0].astrometric_catalog, sm.astrometric_catalog)
            self.assertEqual(self.test_frames[3].photometric_catalog, sm.photometric_catalog)
            self.assertEqual(Frame.NEOX_SUB_FRAMETYPE, sm.frame.frametype)
            self.assertAlmostEqual(18.7, sm.obs_mag, 2)
            self.assertAlmostEqual(0.003, sm.err_obs_mag, 2)
            self.assertAlmostEqual(69.0, sm.obs_ra, 4)
            self.assertAlmostEqual(-42.0, sm.obs_dec, 4)
        self.assertAlmostEqual(250.0, sms[0].snr, 4)
        self.assertAlmostEqual(333.3333, sms[1].snr, 4)


class TestRoboMean(SimpleTestCase):

    def setUp(self):
        self.null_results = { 'mean' : 0.0, 'stddev' : 0.0, 'skewness' : 0.0, 'kurtosis' : 0.0, 'nfinal' : 0 }

    def compare_dict(self, expected_params, params, tolerance=6):
        self.assertEqual(len(expected_params), len(params))
        for i in expected_params:
            if isinstance(i, int):
                self.assertEqual(expected_params[i], params[i])
            else:
                self.assertAlmostEqual(expected_params[i], params[i], tolerance)

    def test_all_nonfinite(self):
        data = np.array([ np.nan, np.inf, -np.inf ])

        results = robomean(data)

        self.assertEquals(self.null_results, results)

    def test_chatgpt(self):
        expected_results = {'mean': 5.0, 'stddev': 2.1380898952484, 'skewness': 0.5371324419975,
                            'kurtosis': -0.8706057071686, 'nfinal' : 8}

        data = np.array([2, 4, 4, 4, 5, 5, 7, 9])

        results = robomean(data)

        self.compare_dict(expected_results, results)

    def test_outlier(self):
        expected_results = {'mean': 4.4285712, 'stddev': 1.5118578672409,
                            'skewness':  0.1164269447327,
                            'kurtosis': -0.8447067737579, 'nfinal' : 7}

        data = np.array([2, 4, 4, 4, 5, 5, 7, 90])

        results = robomean(data, 2.0, 0.5)

        self.compare_dict(expected_results, results)

class TestSkysclim(SimpleTestCase):

    def setUp(self):
        self.test_banzaifilename = os.path.join('photometrics', 'tests', 'banzai_test_frame.fits')
        self.data =fits.getdata(self.test_banzaifilename)
        random.seed(42)

        return super().setUp()

    def compare_dict(self, expected_params, params, tolerance=6):
        self.assertEqual(len(expected_params), len(params))
        for i in expected_params:
            if isinstance(i, int):
                self.assertEqual(expected_params[i], params[i])
            else:
                self.assertAlmostEqual(expected_params[i], params[i], tolerance)

    def test1(self):
        expected_results = {'lowval' : 301.641754, 'hival' : 571.155273, 'mean' : 402.709320, 'stddev' : 33.689190}

        results = skysclim(self.data)

        self.compare_dict(expected_results, results)

class TestTrimCatalog(FITSUnitTest):

    def setUp(self):
        super().setUp()
        self.test_ldac_header, self.test_ldac_catalog = extract_catalog(self.test_ldacfilename)
        return

    def test1(self):
        expected_result = 489
        expected_row3_xwin = 913.8963183909042
        expected_row3_ywin = 2013.7001412377094

        result = trim_catalog(self.test_ldac_catalog)

        self.assertEqual(expected_result, len(result))
        self.assertAlmostEqual(expected_row3_xwin, result[3]['ccd_x'])
        self.assertAlmostEqual(expected_row3_ywin, result[3]['ccd_y'])


class TestMakeObjectDirectoryFromBlock(TestCase):

    def setUp(self):
        # Add trailing directory seperator
        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.test_data_root = os.path.join(self.test_dir, '')

        # Create test body
        params = {  'provisional_name' : 'N999r0q',
                    'abs_mag'       : 21.0,
                    'slope'         : 0.15,
                    'epochofel'     : '2015-03-19 00:00:00',
                    'meananom'      : 325.2636,
                    'argofperih'    : 85.19251,
                    'longascnode'   : 147.81325,
                    'orbinc'        : 8.34739,
                    'eccentricity'  : 0.1896865,
                    'meandist'      : 1.2176312,
                    'source_type'   : 'U',
                    'elements_type' : 'MPC_MINOR_PLANET',
                    'active'        : True,
                    'origin'        : 'M',
                    }
        self.test_body, created = Body.objects.get_or_create(**params)

        # Create test proposal
        neo_proposal_params = { 'code'  : 'LCO2015A-009',
                                'title' : 'LCOGT NEO Follow-up Network'
                              }
        self.neo_proposal, created = Proposal.objects.get_or_create(**neo_proposal_params)

        # Create test SuperBlock and two Blocks, one observed, one not
        sblock_params = {
                         'body'     : self.test_body,
                         'proposal' : self.neo_proposal,
                         'groupid'  : self.test_body.current_name() + '_LSC_20170308-20170309',
                         'block_start' : parse('2017-03-08 05:05:00'),
                         'block_end'  : parse('2017-03-09 05:22:36'),
                         'tracking_number' : '0000358587',
                         'active'   : False
                       }
        self.test_sblock = SuperBlock.objects.create(**sblock_params)
        block_params = { 'telclass' : '1m0',
                         'site'     : 'LSC',
                         'body'     : self.test_body,
                         'superblock' : self.test_sblock,
                         'block_start' : parse('2017-03-08 05:05:00'),
                         'block_end'  : parse('2017-03-08 05:22:36'),
                         'request_number' : '0001358587',
                         'num_exposures' : 6,
                         'exp_length' : 120.0,
                         'active'   : False,
                         'num_observed' : 1,
                         'when_observed' : '2017-03-08 05:15:00'
                       }
        self.test_block1 = Block.objects.create(**block_params)
        block_params['block_start'] = block_params['block_start'] + timedelta(days=1)
        block_params['block_end'] = block_params['block_end'] + timedelta(days=1)
        block_params['request_number'] = '0001358591'
        block_params['num_observed'] = None
        block_params['when_observed'] = None
        self.test_block2 = Block.objects.create(**block_params)

        # Create test frames
        frame_params = {    'sitecode': 'W85',
                            'instrument': 'fl15',
                            'filter': 'w',
                            'filename': 'lsc1m005-fl15-20170307-0121-e91.fits',
                            'exptime': 120.0,
                            'midpoint': datetime(2017, 3, 8, 5, 6, 40),
                            'block': self.test_block1,
                            'zeropoint': -99,
                            'zeropoint_err': -99,
                            'fwhm': 1.9080,
                            'frametype': Frame.BANZAI_RED_FRAMETYPE,
                            'rms_of_fit': None,
                            'nstars_in_fit': None,
                            'frameid' : '-1234',
                            'astrometric_catalog': ' ',
                            'photometric_catalog': ' '
                        }
        self.test_frame1, created = Frame.objects.get_or_create(**frame_params)
        frame_params['filename'] = frame_params['filename'].replace('0121', '0122')
        frame_params['midpoint'] += timedelta(seconds=120+30)
        frame_params['frameid'] = '-1235'
        self.test_frame2, created = Frame.objects.get_or_create(**frame_params)

        self.blockuid = "123456"
        self.expected_directory = os.path.join(self.test_data_root, '20170307',
                                          self.test_body.current_name() + '_' + self.blockuid, '')

        self.expected_old_directory = os.path.join(self.test_data_root, '2017', '20170307',
                                          self.test_body.current_name() + '_' + self.blockuid, '')
        self.time_now = datetime(2017, 3, 9, 5, 0)
        self.oldblock_time_now = datetime(2025, 3, 9, 5, 0)

    def tearDown(self) -> None:
        try:
            os.removedirs(self.expected_directory)
        except FileNotFoundError:
            pass
        try:
            os.removedirs(self.expected_old_directory)
        except FileNotFoundError:
            pass
        finally:
            try:
                os.rmdir(self.test_data_root)
            except FileNotFoundError:
                pass

    def mock_header(self):
        header = {
            "DAY_OBS" : "2017-03-07",
            "BLKUID" : "123456"
            }
        return header

    def test_basics(self):
        self.assertEqual(2, Block.objects.count())
        self.assertEqual(1, Block.objects.filter(num_observed__gte=1).count())
        self.assertEqual(1, Block.objects.exclude(num_observed=1).count())
        self.assertEqual(2, Frame.objects.count())

    @patch('core.models.blocks.lco_api_call', mock_header)
    def test_observed_block(self):

        directory = make_object_directory_from_block(self.test_data_root, self.test_block1, self.time_now)

        self.assertEqual(self.expected_directory, directory)

    def test_unobserved_block(self):

        directory = make_object_directory_from_block(self.test_data_root, self.test_block2, self.time_now)

        self.assertEqual(None, directory)

    @patch('core.models.blocks.lco_api_call', mock_header)
    def test_older_observed_block(self):

        directory = make_object_directory_from_block(self.test_data_root, self.test_block1, self.oldblock_time_now)

        self.assertEqual(self.expected_old_directory, directory)

    def test_older_unobserved_block(self):

        directory = make_object_directory_from_block(self.test_data_root, self.test_block2, self.oldblock_time_now)

        self.assertEqual(None, directory)


class TestReadReferenceFrameHeader(SimpleTestCase):

    def setUp(self) -> None:
        super().setUp()


        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.test_reffilename = os.path.join('photometrics', 'tests', 'reference_test_frame.fits')
        self.header = fits.getheader(self.test_reffilename)

    def tearDown(self) -> None:
        try:
            os.removedirs(self.test_dir)
        except FileNotFoundError:
            pass

    def test_1(self):
        expected_params =  { 
                            'sitecode' : 'E10',
                            'instrument' : 'ep09',
                            'filter' : 'zs',
                            'filename' : os.path.basename(self.test_reffilename),
                            'exptime' : self.header['EXPTIME'],
                            'midpoint' : Time(6.121553867270E+04, format='mjd').to_datetime() + timedelta(seconds=self.header['EXPTIME']) / 2.0,
                            'zeropoint' : 25.0,
                            'zeropoint_err' : None,
                            'zeropoint_src' : None,
                            'fwhm' : self.header['FWHMMDIN'],
                            'frametype': Frame.REFERENCE_FRAMETYPE,
        }
        expected_params['midpoint'] = expected_params['midpoint'].replace(microsecond=0)  # Remove microseconds for comparison

        params = read_reference_frame_header(self.test_reffilename)

        self.assertEqual(expected_params, params)


class TestFunpackRawMEF(SimpleTestCase):
    """Raw multi-extension frames (e.g. multi-amp e00s) have every extension named SCI."""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.addCleanup(shutil.rmtree, self.test_dir)
        self.amps = [array(range(16), dtype='int16').reshape(4, 4) + 100 * i for i in range(2)]
        hdus = [fits.PrimaryHDU()] + [fits.CompImageHDU(data=amp, name='SCI') for amp in self.amps]
        self.test_fz_file = os.path.join(self.test_dir, 'test-e00.fits.fz')
        fits.HDUList(hdus).writeto(self.test_fz_file)
        self.unpacked_file = self.test_fz_file.replace('.fz', '')

    def test_raw_mef_keeps_all_sci_extensions(self):
        status = funpack_fits_file(self.test_fz_file, all_hdus=True)

        self.assertEqual(0, status)
        with fits.open(self.unpacked_file) as hdulist:
            self.assertEqual(3, len(hdulist))
            self.assertEqual(['SCI', 'SCI'], [hdu.name for hdu in hdulist[1:]])
            for hdu, amp in zip(hdulist[1:], self.amps):
                assert_allclose(amp, hdu.data)

    def test_raw_mef_sci_only(self):
        status = funpack_fits_file(self.test_fz_file)

        self.assertEqual(0, status)
        with fits.open(self.unpacked_file) as hdulist:
            self.assertEqual(1, len(hdulist))
            assert_allclose(self.amps[0], hdulist[0].data)


class TestSortRocks(SimpleTestCase):
    # Only the symlinking is tested: the returned names are currently '' (make_object_directory
    # returns a path with a trailing separator, so os.path.basename() of it is empty).

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.addCleanup(shutil.rmtree, self.test_dir)
        src = os.path.join('photometrics', 'tests', 'banzai_test_frame.fits')  # OBJECT=XL8B85F, BLKUID=84183606
        self.files = {}
        for red_level in ('e00', 'e91'):
            self.files[red_level] = os.path.join(self.test_dir, f'cpt1m013-kb76-20160606-0396-{red_level}.fits')
            shutil.copyfile(src, self.files[red_level])
        self.object_dir = os.path.join(self.test_dir, 'XL8B85F_84183606')

    def test_links_e00_without_e91(self):
        sort_rocks([self.files['e00']])

        link = os.path.join(self.object_dir, os.path.basename(self.files['e00']))
        self.assertTrue(os.path.islink(link))
        self.assertEqual(self.files['e00'], os.readlink(link))

    def test_skips_e00_when_e91_linked(self):
        sort_rocks([self.files['e91'], self.files['e00']])

        self.assertTrue(os.path.islink(os.path.join(self.object_dir, os.path.basename(self.files['e91']))))
        self.assertFalse(os.path.lexists(os.path.join(self.object_dir, os.path.basename(self.files['e00']))))


class TestGetOrCreateCatalogSources(TestCase):

    def setUp(self):
        self.frame = Frame.objects.create(sitecode='K91', filter='rp', filename='cpt1m010-fa14-20260731-0099-e92_ldac.fits',
                                          midpoint=datetime(2026, 7, 31, 18, 0), frametype=Frame.BANZAI_LDAC_CATALOG)

    def make_table(self, obs_mag, obs_mag_err):
        n = len(obs_mag)
        cols = {'ccd_x': [10.0] * n, 'ccd_y': [20.0] * n, 'obs_ra': [240.4] * n, 'obs_dec': [22.1] * n,
                'obs_ra_err': [1e-5] * n, 'obs_dec_err': [1e-5] * n, 'obs_sky_bkgd': [100.0] * n,
                'major_axis': [2.0] * n, 'minor_axis': [1.5] * n, 'ccd_pa': [30.0] * n, 'flags': [0] * n,
                'flux_max': [1000.0] * n, 'threshold': [20.0] * n,
                'obs_mag': obs_mag, 'obs_mag_err': obs_mag_err}
        return Table(cols)

    def test_multi_aperture_uses_the_fitted_aperture(self):
        mags = [[15.0 + 0.1 * i for i in range(8)]]
        errs = [[0.01 * (i + 1) for i in range(8)]]
        table = self.make_table(mags, errs)
        # as the zeropoint stage leaves the header: column 4 fitted, with an 11.0 px radius
        header = {'zp_aperture_index': 4, 'zeropoint_aperture_pixels': 11.0, 'pixel_scale': 0.389}

        num_created, num_in_table = get_or_create_CatalogSources(table, self.frame, header)

        self.assertEqual((1, 1), (num_created, num_in_table))
        src = CatalogSources.objects.get(frame=self.frame)
        self.assertAlmostEqual(15.4, src.obs_mag, places=5)
        self.assertAlmostEqual(0.05, src.err_obs_mag, places=5)
        self.assertAlmostEqual(11.0 * 0.389, src.aperture_size, places=5)

    def test_multi_aperture_needs_the_fitted_aperture(self):
        table = self.make_table([[15.0, 15.1, 15.2]], [[0.01, 0.01, 0.01]])

        with self.assertRaisesRegex(NeoException, "no 'zp_aperture_index'"):
            get_or_create_CatalogSources(table, self.frame, {'aperture_radius_arcsec': 1.0})
        self.assertEqual(0, CatalogSources.objects.count())

    def test_single_aperture_header_radius(self):
        table = self.make_table([15.5], [0.02])

        get_or_create_CatalogSources(table, self.frame, {'aperture_radius_arcsec': 1.6})

        src = CatalogSources.objects.get(frame=self.frame)
        self.assertAlmostEqual(15.5, src.obs_mag, places=5)
        self.assertAlmostEqual(1.6, src.aperture_size, places=5)

    def test_single_aperture_default_radius(self):
        table = self.make_table([15.5], [0.02])

        get_or_create_CatalogSources(table, self.frame)

        src = CatalogSources.objects.get(frame=self.frame)
        self.assertAlmostEqual(1.0, src.aperture_size, places=5)

    def test_multi_aperture_real_catalog_records_fitted_aperture_radius(self):
        # as the zeropoint stage leaves the header: aperture index 4 (22.00 px diameter) fitted,
        # 11.0 px = 8.58" radius on this 0.78"/pix frame
        catfile = os.path.join('photometrics', 'tests', 'banzai_test_multiaper_ldac.fits')
        header, table = extract_catalog(catfile, 'BANZAI_LDAC', flag_filter=7)
        header['zp_aperture_index'] = 4
        header['zeropoint_aperture_pixels'] = 11.0

        get_or_create_CatalogSources(table, self.frame, header)

        src = CatalogSources.objects.filter(frame=self.frame).first()
        self.assertAlmostEqual(11.0 * header['pixel_scale'], src.aperture_size, places=2)
        self.assertAlmostEqual(table['obs_mag'][0][4], src.obs_mag, places=5)
