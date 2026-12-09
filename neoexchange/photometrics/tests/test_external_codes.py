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

import os
from glob import glob
import tempfile
from unittest import skipIf
import warnings
import shutil
import threading
from copy import deepcopy

import astropy.units as u
from astropy.io import fits
from astropy.table import QTable
from astropy.stats import sigma_clipped_stats
from numpy import array, arange
from astropy.tests.helper import assert_quantity_allclose

from numpy import array, arange, dtype
from numpy.testing import assert_allclose

from django.test import TestCase, SimpleTestCase
from django.forms.models import model_to_dict

# Import module to test
from photometrics.external_codes import *
from photometrics.catalog_subs import funpack_fits_file, get_header, extract_catalog

# Disable logging during testing
import logging
logger = logging.getLogger(__name__)

from core.models import frame
from core.models.body import Body, Designations
from core.models.frame import Frame
from core.models.blocks import Block, SuperBlock

class ExternalCodeUnitTest(TestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        # A cleanup still runs when a subclass setUp() raises, which tearDown() does not
        self.addCleanup(self.remove_test_dir)

        # Path to the config files
        self.source_dir = os.path.abspath(os.path.join('photometrics', 'configs'))

        self.testfits_dir = os.path.abspath(os.path.join('photometrics', 'tests'))
        self.test_fits_file = os.path.abspath(os.path.join(self.testfits_dir, 'example-sbig-e10.fits'))
        self.test_fits_catalog = os.path.abspath(os.path.join(self.testfits_dir, 'ldac_test_catalog.fits'))
        self.test_banzai_file = os.path.abspath(os.path.join(self.testfits_dir, 'banzai_test_frame.fits'))
        self.test_banzai_rms_file = os.path.abspath(os.path.join(self.testfits_dir, 'banzai_test_frame.rms.fits'))

        self.test_GAIADR2_catalog = os.path.abspath(os.path.join('photometrics', 'tests', 'GAIA-DR2.cat'))

        self.test_fits_file_set1_1 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'cpt1m010-kb70-20160225-0098-e90.fits'))
        self.test_fits_file_set1_2 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'cpt1m010-kb70-20160225-0099-e90.fits'))
        self.test_fits_file_set1_3 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'cpt1m010-kb70-20160225-0100-e90.fits'))
        self.test_fits_file_set1_4 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'cpt1m010-kb70-20160225-0101-e90.fits'))
        self.test_fits_file_set1_5 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'cpt1m010-kb70-20160225-0102-e90.fits'))
        self.test_fits_file_set1_6 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'cpt1m010-kb70-20160225-0103-e90.fits'))
        self.test_fits_file_set1_7 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'cpt1m010-kb70-20160225-0104-e90.fits'))
        self.test_fits_file_set1_8 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'cpt1m010-kb70-20160225-0105-e90.fits'))

        self.test_fits_file_set2_1 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'elp1m008-fl05-20160225-0095-e90.fits'))
        self.test_fits_file_set2_2 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'elp1m008-fl05-20160225-0096-e90.fits'))
        self.test_fits_file_set2_3 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'elp1m008-fl05-20160225-0097-e90.fits'))
        self.test_fits_file_set2_4 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'elp1m008-fl05-20160225-0098-e90.fits'))
        self.test_fits_file_set2_5 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'elp1m008-fl05-20160225-0099-e90.fits'))
        self.test_fits_file_set2_6 = os.path.abspath(os.path.join(os.path.expanduser('~'), 'test_mtdlink', 'elp1m008-fl05-20160225-0100-e90.fits'))

        self.test_obs_file = os.path.abspath(os.path.join('astrometrics', 'tests', 'test_mpcobs_WSAE9A6.dat'))

        self.debug_print = False

        self.remove = True

    def remove_test_dir(self):
        if getattr(self, 'remove', True):
            try:
                shutil.rmtree(self.test_dir)
                if getattr(self, 'debug_print', False):
                    print("Removed", self.test_dir)
            except OSError:
                print("Error removing temporary test directory", self.test_dir)


class TestMTDLINKRunner(ExternalCodeUnitTest):

    def test_setup_mtdlink_dir_bad_destdir(self):

        expected_status = -2

        status = setup_mtdlink_dir(self.source_dir, os.path.join('/usr/share/wibble'))

        self.assertEqual(expected_status, status)

    def test_setup_mtdlink_dir_bad_srcdir(self):

        expected_status = -1

        status = setup_mtdlink_dir('wibble', self.test_dir)

        self.assertEqual(expected_status, status)

    def test_setup_mtdlink_dir(self):

        expected_status = 0

        status = setup_mtdlink_dir(self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

    def test_run_mtdlink_nofile(self):

        param_file = 'mtdi.lcogt.param'

        pa_rate_dict = make_pa_rate_dict(pa=255.0, deltapa=10.0, minrate=0.95, maxrate=1.0)

        catalog_type = 'LCOGT'

        expected_cmdline = 'time mtdlink -verbose -paramfile mtdi.lcogt.param -CPUTIME 1600 -MAXMISSES 3 -FILTER_PA 255.0 -FILTER_DELTAPA 10.0 -FILTER_MINRATE 0.38 -FILTER_MAXRATE 0.40'
        cmdline = run_mtdlink(self.source_dir, self.test_dir, [], 8, param_file, pa_rate_dict, catalog_type, binary='mtdlink', dbg=True)

        self.assertEqual(expected_cmdline, cmdline)

    def test_run_mtdlink_file(self):

        param_file = 'mtdi.lcogt.param'

        pa_rate_dict = make_pa_rate_dict(pa=255.0, deltapa=10.0, minrate=0.95, maxrate=1.0)

        catalog_type = 'FITS_LDAC'

        expected_status = -43
        status = run_mtdlink(self.source_dir, self.test_dir, ['foo.fits', 'foo2.fits', 'foo3.fits'], 3, param_file, pa_rate_dict, catalog_type, binary='mtdlink', dbg=True)

        self.assertEqual(expected_status, status)

#    @skipIf(find_binary("mtdlink") is None, "Could not find MTDLINK binary ('mtdlink') in PATH")
    @skipIf(True, "Needs FITS files")
    def test_run_mtdlink_realfile(self):

        expected_status = 0
        expected_line1_sext_file = '       418     17.195   1182.871  15.2507    6.1       1.244      4.62   0  4.20        59298.4    16 141.91405 -13.52058'
        expected_line1 = 'DETSV2.0'
        expected_line1_file = 'mtdlink: Starting verbose mode'

        test_fits_file_set1_1 = self.test_fits_file_set1_1
        test_fits_file_set1_2 = self.test_fits_file_set1_2
        test_fits_file_set1_3 = self.test_fits_file_set1_3
        test_fits_file_set1_4 = self.test_fits_file_set1_4
        test_fits_file_set1_5 = self.test_fits_file_set1_5
        test_fits_file_set1_6 = self.test_fits_file_set1_6
        test_fits_file_set1_7 = self.test_fits_file_set1_7
        test_fits_file_set1_8 = self.test_fits_file_set1_8

        test_file_list = []
        test_file_list.append(test_fits_file_set1_1)
        test_file_list.append(test_fits_file_set1_2)
        test_file_list.append(test_fits_file_set1_3)
        test_file_list.append(test_fits_file_set1_4)
        test_file_list.append(test_fits_file_set1_5)
        test_file_list.append(test_fits_file_set1_6)
        test_file_list.append(test_fits_file_set1_7)
        test_file_list.append(test_fits_file_set1_8)

        param_file = 'mtdi.lcogt.param'

        for f in test_file_list:
            sext_file = os.path.basename(f).replace('.fits', '.sext')
            sext_file = os.path.join(self.test_dir, sext_file)
            # If the file exists and is a link (or a broken link), then remove it
            if os.path.lexists(sext_file) and os.path.islink(sext_file):
                os.unlink(sext_file)
            if not os.path.exists(sext_file):
                os.symlink(f.replace('.fits', '.sext'), sext_file)

        pa_rate_dict = make_pa_rate_dict(pa=255.0, deltapa=10.0, minrate=0.95, maxrate=1.0)

        catalog_type = 'LCOGT'

        status = run_mtdlink(self.source_dir, self.test_dir, test_file_list, 8, param_file, pa_rate_dict, catalog_type)

        self.assertEqual(expected_status, status)

        if self.debug_print:
            print(glob(os.path.join(self.test_dir, '*')))
        input_fits_1 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0098-e90.fits')
        self.assertTrue(os.path.exists(input_fits_1))
        input_fits_2 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0099-e90.fits')
        self.assertTrue(os.path.exists(input_fits_2))
        input_fits_3 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0100-e90.fits')
        self.assertTrue(os.path.exists(input_fits_3))
        input_fits_4 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0101-e90.fits')
        self.assertTrue(os.path.exists(input_fits_4))
        input_fits_5 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0102-e90.fits')
        self.assertTrue(os.path.exists(input_fits_5))
        input_fits_6 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0103-e90.fits')
        self.assertTrue(os.path.exists(input_fits_6))
        input_fits_7 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0104-e90.fits')
        self.assertTrue(os.path.exists(input_fits_7))
        input_fits_8 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0105-e90.fits')
        self.assertTrue(os.path.exists(input_fits_8))

        input_sext_1 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0098-e90.sext')
        self.assertTrue(os.path.exists(input_sext_1))
        test_fh_file = open(input_sext_1, 'r')
        test_lines_file = test_fh_file.readlines()
        test_fh_file.close()
        self.assertEqual(472, len(test_lines_file))
        self.assertEqual(expected_line1_sext_file, test_lines_file[0].rstrip())
        input_sext_2 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0099-e90.sext')
        self.assertTrue(os.path.exists(input_sext_2))
        input_sext_3 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0100-e90.sext')
        self.assertTrue(os.path.exists(input_sext_3))
        input_sext_4 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0101-e90.sext')
        self.assertTrue(os.path.exists(input_sext_4))
        input_sext_5 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0102-e90.sext')
        self.assertTrue(os.path.exists(input_sext_5))
        input_sext_6 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0103-e90.sext')
        self.assertTrue(os.path.exists(input_sext_6))
        input_sext_7 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0104-e90.sext')
        self.assertTrue(os.path.exists(input_sext_7))
        input_sext_8 = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0105-e90.sext')
        self.assertTrue(os.path.exists(input_sext_8))

        output_mtds = os.path.join(self.test_dir, 'cpt1m010-kb70-20160225-0098-e90.mtds')
        self.assertTrue(os.path.exists(output_mtds))
        test_fh = open(output_mtds, 'r')
        test_lines = test_fh.readlines()
        test_fh.close()

        # Expected value is 10 lines of intro plus 200 sources
        self.assertEqual(10+200, len(test_lines))
        self.assertEqual(expected_line1, test_lines[0].rstrip())

        output_file = os.path.join(self.test_dir, 'mtdlink_output.out')
        self.assertTrue(os.path.exists(output_file))
        test_fh_file = open(output_file, 'r')
        test_lines_file = test_fh_file.readlines()
        test_fh_file.close()

        # Expected value is 58 lines
        self.assertEqual(58, len(test_lines_file))
        self.assertEqual(expected_line1_file, test_lines_file[0].rstrip())

#    @skipIf(find_binary("mtdlink") is None, "Could not find MTDLINK binary ('mtdlink') in PATH")
    @skipIf(True, "Needs FITS files")
    def test_run_mtdlink_realfile_different_set(self):

        expected_status = 0
        expected_line1_sext_file = '      5021      5.602   3418.469  21.1217 -80.7    3.268     6.21   0  0.98   1506.9    4 164.15665  39.42453'
        expected_line1 = 'DETSV2.0'
        expected_line1_file = 'mtdlink: Starting verbose mode'

        test_fits_file_set2_1 = self.test_fits_file_set2_1
        test_fits_file_set2_2 = self.test_fits_file_set2_2
        test_fits_file_set2_3 = self.test_fits_file_set2_3
        test_fits_file_set2_4 = self.test_fits_file_set2_4
        test_fits_file_set2_5 = self.test_fits_file_set2_5
        test_fits_file_set2_6 = self.test_fits_file_set2_6

        test_file_list = [test_fits_file_set2_1, test_fits_file_set2_2, test_fits_file_set2_3, test_fits_file_set2_4,
                          test_fits_file_set2_5, test_fits_file_set2_6]

        param_file = 'mtdi.lcogt.param'

        for f in test_file_list:
            sext_file = os.path.basename(f).replace('.fits', '.sext')
            sext_file = os.path.join(self.test_dir, sext_file)
            # If the file exists and is a link (or a broken link), then remove it
            if os.path.lexists(sext_file) and os.path.islink(sext_file):
                os.unlink(sext_file)
            if not os.path.exists(sext_file):
                os.symlink(f.replace('.fits', '.sext'), sext_file)

        pa_rate_dict = make_pa_rate_dict(pa=345.0, deltapa=25.0, minrate=1.15, maxrate=1.25)

        catalog_type = 'LCOGT'

        status = run_mtdlink(self.source_dir, self.test_dir, test_file_list, 6, param_file, pa_rate_dict, catalog_type)

        self.assertEqual(expected_status, status)

        if self.debug_print:
            print(glob(os.path.join(self.test_dir, '*')))
        input_fits_1 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0095-e90.fits')
        self.assertTrue(os.path.exists(input_fits_1))
        input_fits_2 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0096-e90.fits')
        self.assertTrue(os.path.exists(input_fits_2))
        input_fits_3 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0097-e90.fits')
        self.assertTrue(os.path.exists(input_fits_3))
        input_fits_4 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0098-e90.fits')
        self.assertTrue(os.path.exists(input_fits_4))
        input_fits_5 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0099-e90.fits')
        self.assertTrue(os.path.exists(input_fits_5))
        input_fits_6 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0100-e90.fits')
        self.assertTrue(os.path.exists(input_fits_6))

        input_sext_1 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0095-e90.sext')
        self.assertTrue(os.path.exists(input_sext_1))
        test_fh_file = open(input_sext_1, 'r')
        test_lines_file = test_fh_file.readlines()
        test_fh_file.close()
        self.assertEqual(7189, len(test_lines_file))
        self.assertEqual(expected_line1_sext_file, test_lines_file[0].rstrip())
        input_sext_2 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0096-e90.sext')
        self.assertTrue(os.path.exists(input_sext_2))
        input_sext_3 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0097-e90.sext')
        self.assertTrue(os.path.exists(input_sext_3))
        input_sext_4 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0098-e90.sext')
        self.assertTrue(os.path.exists(input_sext_4))
        input_sext_5 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0099-e90.sext')
        self.assertTrue(os.path.exists(input_sext_5))
        input_sext_6 = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0100-e90.sext')
        self.assertTrue(os.path.exists(input_sext_6))

        output_mtds = os.path.join(self.test_dir, 'elp1m008-fl05-20160225-0095-e90.mtds')
        self.assertTrue(os.path.exists(output_mtds))
        test_fh = open(output_mtds, 'r')
        test_lines = test_fh.readlines()
        test_fh.close()

        # Expected value is 8 lines of intro plus 132 sources
        self.assertEqual(8+132, len(test_lines))
        self.assertEqual(expected_line1, test_lines[0].rstrip())

        output_file = os.path.join(self.test_dir, 'mtdlink_output.out')
        self.assertTrue(os.path.exists(output_file))
        test_fh_file = open(output_file, 'r')
        test_lines_file = test_fh_file.readlines()
        test_fh_file.close()

        # Expected value is 58 lines
        self.assertEqual(52, len(test_lines_file))
        self.assertEqual(expected_line1_file, test_lines_file[0].rstrip())


class TestSCAMPRunner(ExternalCodeUnitTest):

    def test_setup_scamp_dir_bad_destdir(self):

        expected_status = -2

        status = setup_scamp_dir(self.source_dir, os.path.join('/usr/share/wibble'))

        self.assertEqual(expected_status, status)

    def test_setup_scamp_dir_bad_srcdir(self):

        expected_status = -1

        status = setup_scamp_dir('wibble', self.test_dir)

        self.assertEqual(expected_status, status)

    def test_setup_scamp_dir(self):

        expected_status = 0

        status = setup_scamp_dir(self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, 'scamp_neox_gaiadr3.cfg')))

    def test_setup_scamp_dir_dr2(self):

        expected_status = 0

        status = setup_scamp_dir(self.source_dir, self.test_dir, 'gaia-dr2.cat')

        self.assertEqual(expected_status, status)
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, 'scamp_neox_gaiadr2.cfg')))

    def test_setup_scamp_dir_dr4(self):
        # There is no DR4-specific config; the DR3 one names no catalog itself
        expected_status = 0

        status = setup_scamp_dir(self.source_dir, self.test_dir, 'GAIA-DR4_228.33+38.40_13.6500mx13.6500m_2026.5271.cat')

        self.assertEqual(expected_status, status)
        self.assertEqual(['scamp_neox_gaiadr3.cfg'], default_scamp_config_files('GAIA-DR4_228.33+38.40_13.6500mx13.6500m_2026.5271.cat'))
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, 'scamp_neox_gaiadr3.cfg')))

    def test_scamp_options_dr4(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR4_228.33+38.40_13.6500mx13.6500m_2026.5271.cat -POSANGLE_MAXERR 1 -MATCH_FLIPPED N -XML_NAME foo_2m0.xml'

        options = determine_scamp_options('foo_2m0.ldac', external_cat_name='/tmp/foo/GAIA-DR4_228.33+38.40_13.6500mx13.6500m_2026.5271.cat')

        self.assertEqual(expected_options, options)

    def test_scamp_options(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR3.cat -XML_NAME foo.xml'

        options = determine_scamp_options('foo.ldac')

        self.assertEqual(expected_options, options)

    def test_scamp_options_0m4_no_distortion(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR3.cat -XML_NAME foo_0m4.xml'

        options = determine_scamp_options('foo_0m4.ldac')

        self.assertEqual(expected_options, options)

    def test_scamp_options_2m0_no_distortion(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR3.cat -POSANGLE_MAXERR 1 -MATCH_FLIPPED N -XML_NAME foo_2m0.xml'

        options = determine_scamp_options('foo_2m0.ldac')

        self.assertEqual(expected_options, options)

    def test_scamp_options_epoch_refcat(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR3_240.24-22.24_20.4726mx20.4726m_2026.5271.cat -POSANGLE_MAXERR 1 -MATCH_FLIPPED N -XML_NAME foo_2m0.xml'

        options = determine_scamp_options('foo_2m0.ldac', external_cat_name='/tmp/foo/GAIA-DR3_240.24-22.24_20.4726mx20.4726m_2026.5271.cat')

        self.assertEqual(expected_options, options)

    def test_scamp_options_1m0_distortion(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR3.cat -DISTORT_DEGREES 3 -PROJECTION_TYPE TPV -XML_NAME test1m0-fa##-date.xml'

        options = determine_scamp_options('test1m0-fa##-date.ldac')

        self.assertEqual(expected_options, options)

    def test_scamp_options_1m0_distortion_4th_order(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR3.cat -DISTORT_DEGREES 4 -PROJECTION_TYPE TPV -XML_NAME test1m0-fa##-date.xml'

        options = determine_scamp_options('test1m0-fa##-date.ldac', distort_degrees=4)

        self.assertEqual(expected_options, options)

    def test_scamp_options_0m4_distortion_5th_order(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR3.cat -DISTORT_DEGREES 5 -PROJECTION_TYPE TPV -XML_NAME test1m0-fa##-date.xml'

        options = determine_scamp_options('test1m0-fa##-date.ldac', distort_degrees=5)

        self.assertEqual(expected_options, options)

    def test_scamp_options_1m0_no_distortion(self):

        expected_options = '-ASTREF_CATALOG FILE -ASTREFCAT_NAME GAIA-DR3.cat -XML_NAME test1m0-fa##-date.xml'

        options = determine_scamp_options('test1m0-fa##-date.ldac', distort_degrees=1)

        self.assertEqual(expected_options, options)

    @skipIf(find_binary("scamp") is None, "Could not find SCAMP binary ('scamp') in PATH")
    def test_run_scamp_realfile(self):
        # Symlink in DR2 and LDAC catalogs into test directory
        os.symlink(self.test_GAIADR2_catalog, os.path.join(self.test_dir,os.path.basename(self.test_GAIADR2_catalog)))
        os.symlink(self.test_fits_catalog, os.path.join(self.test_dir,os.path.basename(self.test_fits_catalog)))

        expected_status = 0
        expected_line1 = 'EQUINOX =        2000.00000000 / Mean equinox'

        status = run_scamp(self.source_dir, self.test_dir, self.test_fits_catalog, refcatalog=os.path.basename(self.test_GAIADR2_catalog))

        self.assertEqual(expected_status, status)
        if self.debug_print: print(glob(os.path.join(self.test_dir, '*')))

        header_file = os.path.basename(self.test_fits_catalog).replace('fits', 'head')
        output_header = os.path.join(self.test_dir, header_file)
        self.assertTrue(os.path.exists(output_header), msg=output_header + ' is missing')
        self.assertFalse(os.path.exists(self.test_fits_catalog.replace('fits', 'head')), msg=output_header + ' exists in the wrong place')

        test_fh = open(output_header, 'r')
        test_lines = test_fh.readlines()
        test_fh.close()

        # The number of cards depends on the SCAMP version (29 up to 2.13, 30 from 2.15 which adds
        # EXTNAME), so check the content rather than line count and position
        cards = {line[:8].rstrip(): line.rstrip() for line in test_lines if line[8:10] == '= '}
        self.assertEqual(expected_line1, cards.get('EQUINOX'))
        for key in ['RADESYS', 'CTYPE1', 'CTYPE2', 'CRVAL1', 'CRVAL2', 'CRPIX1', 'CRPIX2', 'CD1_1', 'CD1_2', 'CD2_1', 'CD2_2']:
            self.assertIn(key, cards)
        self.assertEqual("CTYPE1  = 'RA---TAN'", cards['CTYPE1'][:20])
        self.assertAlmostEqual(219.8357, float(cards['CRVAL1'].split('=')[1].split('/')[0]), 3)
        self.assertAlmostEqual(-9.7675, float(cards['CRVAL2'].split('=')[1].split('/')[0]), 3)
        self.assertEqual('END', test_lines[-1].rstrip())

        xml_file = os.path.basename(self.test_fits_catalog).replace('fits', 'xml')
        output_xml = os.path.join(self.test_dir, header_file)
        self.assertTrue(os.path.exists(output_xml), msg=output_xml + ' is missing')
        self.assertFalse(os.path.exists(self.test_fits_catalog.replace('fits', 'head')), msg=output_xml + ' exists in the wrong place')


class TestSExtractorRunner(ExternalCodeUnitTest):
    def setUp(self):
        super(TestSExtractorRunner, self).setUp()

        # needs to modify the original image for LDAC catalog_type
        shutil.copy(os.path.abspath(self.test_fits_file), self.test_dir)
        self.test_fits_file_COPIED = os.path.join(self.test_dir, 'example-sbig-e10.fits')

        # Disable anything below CRITICAL level as code is "noisy"
        logging.disable(logging.CRITICAL)

        self.remove = True
        self.debug_print = False

    def tearDown(self):
        super(TestSExtractorRunner, self).tearDown()

        if self.remove is False and self.debug_print is True:
            print(f"Test directory= {self.test_dir}")

    def test_setup_sextractor_dir_bad_destdir(self):

        expected_status = -2

        status = setup_sextractor_dir(self.source_dir, os.path.join('/usr/share/wibble'))

        self.assertEqual(expected_status, status)

    def test_setup_sextractor_dir_bad_srcdir(self):

        expected_status = -1

        status = setup_sextractor_dir('wibble', self.test_dir)

        self.assertEqual(expected_status, status)

    def test_setup_sextractor_dir(self):

        expected_configs = default_sextractor_config_files()
        expected_status = 0

        status = setup_sextractor_dir(self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

        for config_file in expected_configs:
            test_file = os.path.join(self.test_dir, config_file)
            self.assertTrue(os.path.exists(test_file), msg=config_file + ' is missing')

    def test_setup_sextractor_dir_ascii(self):

        expected_configs = ['sextractor_neox.conf',
                            'sextractor_ascii.params']
        expected_status = 0

        status = setup_sextractor_dir(self.source_dir, self.test_dir, catalog_type='ASCII')

        self.assertEqual(expected_status, status)

        for config_file in expected_configs:
            test_file = os.path.join(self.test_dir, config_file)
            self.assertTrue(os.path.exists(test_file), msg=config_file + ' is missing')

    def test_setup_sextractor_dir_ldac(self):

        expected_configs = ['sextractor_neox_ldac.conf',
                            'sextractor_ldac.params']
        expected_status = 0

        status = setup_sextractor_dir(self.source_dir, self.test_dir, catalog_type='FITS_LDAC')

        self.assertEqual(expected_status, status)

        for config_file in expected_configs:
            test_file = os.path.join(self.test_dir, config_file)
            self.assertTrue(os.path.exists(test_file), msg=config_file + ' is missing')

    def test_setup_sextractor_dir_multiaper(self):

        expected_configs = ['sextractor_neox_ldac_multiaper.conf',
                            'sextractor_ldac_multiaper.params']
        expected_status = 0

        status = setup_sextractor_dir(self.source_dir, self.test_dir, catalog_type='FITS_LDAC_MULTIAPER')

        self.assertEqual(expected_status, status)

        for config_file in expected_configs:
            test_file = os.path.join(self.test_dir, config_file)
            self.assertTrue(os.path.exists(test_file), msg=config_file + ' is missing')

    def test_setup_sextractor_dir_copies_not_links(self):

        status = setup_sextractor_dir(self.source_dir, self.test_dir, catalog_type='FITS_LDAC_MULTIAPER')

        self.assertEqual(0, status)
        for config_file in default_sextractor_config_files('FITS_LDAC_MULTIAPER'):
            test_file = os.path.join(self.test_dir, config_file)
            self.assertFalse(os.path.islink(test_file), msg=config_file + ' is a symlink')
            with open(os.path.join(self.source_dir, config_file), 'rb') as src, open(test_file, 'rb') as dest:
                self.assertEqual(src.read(), dest.read(), msg=config_file + ' differs from the source')

    def test_setup_sextractor_dir_replaces_old_symlink(self):
        # Re-reducing a directory set up before the configs were copied: the symlink into
        # photometrics/configs must be replaced by a copy, and the source left untouched
        config_file = 'sextractor_neox_ldac_multiaper.conf'
        source_file = os.path.join(self.source_dir, config_file)
        test_file = os.path.join(self.test_dir, config_file)
        os.symlink(source_file, test_file)
        with open(source_file, 'rb') as fh:
            source_before = fh.read()
        source_stat = os.stat(source_file)

        status = setup_sextractor_dir(self.source_dir, self.test_dir, catalog_type='FITS_LDAC_MULTIAPER')

        self.assertEqual(0, status)
        self.assertFalse(os.path.islink(test_file))
        with open(test_file, 'rb') as fh:
            self.assertEqual(source_before, fh.read())
        with open(source_file, 'rb') as fh:
            self.assertEqual(source_before, fh.read())
        self.assertEqual(source_stat.st_mtime_ns, os.stat(source_file).st_mtime_ns)

    def test_setup_sextractor_dir_replaces_old_copy(self):
        config_file = 'sextractor_neox_ldac_multiaper.conf'
        test_file = os.path.join(self.test_dir, config_file)
        with open(test_file, 'w') as fh:
            fh.write("PHOT_APERTURES 1.0\n")

        status = setup_sextractor_dir(self.source_dir, self.test_dir, catalog_type='FITS_LDAC_MULTIAPER')

        self.assertEqual(0, status)
        with open(os.path.join(self.source_dir, config_file), 'rb') as src, open(test_file, 'rb') as dest:
            self.assertEqual(src.read(), dest.read())

    def test_setup_working_dir_missing_config(self):

        status = setup_working_dir(self.source_dir, self.test_dir, ['sextractor_neox_ldac.conf', 'no_such.conf'])

        self.assertEqual(-3, status)
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, 'sextractor_neox_ldac.conf')))
        self.assertFalse(os.path.lexists(os.path.join(self.test_dir, 'no_such.conf')))
        self.assertEqual([], glob(os.path.join(self.test_dir, '*.tmp')))

    def test_setup_working_dir_leaves_identical_copy_alone(self):
        config_file = 'sextractor_neox_ldac.conf'
        test_file = os.path.join(self.test_dir, config_file)
        self.assertEqual(0, setup_working_dir(self.source_dir, self.test_dir, [config_file]))
        stat_before = os.stat(test_file)

        self.assertEqual(0, setup_working_dir(self.source_dir, self.test_dir, [config_file]))

        stat_after = os.stat(test_file)
        self.assertEqual(stat_before.st_ino, stat_after.st_ino)
        self.assertEqual(stat_before.st_mtime_ns, stat_after.st_mtime_ns)

    def test_setup_working_dir_concurrent_workers(self):
        # Several dramatiq workers set up the same reduction directory at the same
        # time (coj2m002-ep08-20260712-0109 was lost to the unlink/relink race).
        # Every call must succeed and a reader must never find the config missing
        # or partly written; alternating between two sources forces replacements.
        config_file = 'sextractor_neox_ldac.conf'
        source_file = os.path.join(self.source_dir, config_file)
        alt_source_dir = os.path.join(self.test_dir, 'alt_configs')
        os.makedirs(alt_source_dir)
        with open(source_file, 'rb') as fh:
            content_a = fh.read()
        content_b = content_a + b"# alternate configuration\n"
        with open(os.path.join(alt_source_dir, config_file), 'wb') as fh:
            fh.write(content_b)
        test_file = os.path.join(self.test_dir, config_file)
        self.assertEqual(0, setup_working_dir(self.source_dir, self.test_dir, [config_file]))

        statuses = []
        bad_reads = []
        stop = threading.Event()

        def writer(index):
            sources = (self.source_dir, alt_source_dir) if index % 2 else (alt_source_dir, self.source_dir)
            for i in range(40):
                statuses.append(setup_working_dir(sources[i % 2], self.test_dir, [config_file]))

        def reader():
            while not stop.is_set():
                try:
                    with open(test_file, 'rb') as fh:
                        content = fh.read()
                except OSError as e:
                    bad_reads.append(repr(e))
                    continue
                if content not in (content_a, content_b):
                    bad_reads.append(f"partial read of {len(content)} bytes")

        writers = [threading.Thread(target=writer, args=(i,)) for i in range(6)]
        readers = [threading.Thread(target=reader) for _ in range(3)]
        for thread in readers + writers:
            thread.start()
        for thread in writers:
            thread.join()
        stop.set()
        for thread in readers:
            thread.join()

        self.assertEqual({0}, set(statuses))
        self.assertEqual([], bad_reads[:5])
        with open(test_file, 'rb') as fh:
            self.assertIn(fh.read(), (content_a, content_b))
        self.assertFalse(os.path.islink(test_file))
        self.assertEqual([], glob(os.path.join(self.test_dir, '*.tmp')))

    def test_run_sextractor_nofile(self):

        expected_status = -4

        status = run_sextractor(self.source_dir, self.test_dir, '')
        self.assertEqual(expected_status, status)

        status = run_sextractor(self.source_dir, self.test_dir, '', catalog_type='ASCII')
        self.assertEqual(expected_status, status)

    def test_run_sextractor_nonfits(self):

        expected_status = -5

        status = run_sextractor(self.source_dir, self.test_dir, self.test_GAIADR2_catalog)
        self.assertEqual(expected_status, status)

        status = run_sextractor(self.source_dir, self.test_dir, self.test_GAIADR2_catalog, catalog_type='ASCII')
        self.assertEqual(expected_status, status)

    def test_run_sextractor_nonfits_sci(self):

        expected_status = -5

        status = run_sextractor(self.source_dir, self.test_dir, self.test_GAIADR2_catalog + '[SCI]')
        self.assertEqual(expected_status, status)

        status = run_sextractor(self.source_dir, self.test_dir, self.test_GAIADR2_catalog + '[SCI]', catalog_type='ASCII')
        self.assertEqual(expected_status, status)

    @skipIf(find_binary("sex") is None, "Could not find SExtractor binary ('sex') in PATH")
    def test_run_sextractor_realfile(self):

        expected_status = 0
        expected_line1 = '#   1 NUMBER                 Running object number'

        status = run_sextractor(self.source_dir, self.test_dir, self.test_fits_file_COPIED, checkimage_type=['BACKGROUND_RMS'], catalog_type='ASCII')

        self.assertEqual(expected_status, status)

        if self.debug_print:
            print(glob(os.path.join(self.test_dir, '*')))

        self.expected_catalog_name = os.path.join(self.test_dir, 'example-sbig-e10.cat')
        self.assertTrue(os.path.exists(self.expected_catalog_name))
        test_fh = open(self.expected_catalog_name, 'r')
        test_lines = test_fh.readlines()
        test_fh.close()

        # Expected value is 14 lines of header plus 2086 sources
        # LP 2022/06/30 Expected sources now 1929 after change in BACK_SIZE
        # 2026/10: 1978 after DETECT_THRESH/ANALYSIS_THRESH 3.0 -> 1.2 sigma (fe1946d0)
        self.assertEqual(14+1978, len(test_lines))
        self.assertEqual(expected_line1, test_lines[0].rstrip())

        output_rms = os.path.join(self.test_dir, os.path.basename(self.test_fits_file.replace('.fits', '.rms.fits')))
        self.assertTrue(os.path.exists(output_rms))

    @skipIf(find_binary("sex") is None, "Could not find SExtractor binary ('sex') in PATH")
    def test_run_sextractor_realfile_defaultldac(self):

        expected_status = 0
        expected_hdus = ['PRIMARY', 'LDAC_IMHEAD', 'LDAC_OBJECTS']
        # First object of the 1.2 sigma catalogue (fe1946d0): a bright star at (1656, 108), not the
        # faint source at (107, 26) that led the 3 sigma catalogue.
        expected_row1 = (1, 1656.4035996071616, 108.35714850266788, 215.3944590157601, -39.48805815465453, 9.430936763957092e-13, 9.81298288572914e-13, 1.2018527236497327e-05, 1.0479385958668002e-05, 1656, 109, 15.626088393980808, 14.470450337140278, 0.33621999357717414, 2.162909984588623, 1.9633129835128784, 13.111555099487305, 0.0034836616832762957, 0.003219008445739746, 14.905628204345703, 1154397.125, 1100.126220703125, 938887.5, 863.4363403320312, 22920.9609375, 3.558934450149536, -15.193305969238281, 0.0011722914641723037, 490.35205078125, -5.378021240234375, 1039, 0.04348069429397583, 1039, 745, 445, 291, 187, 121, 77, 37, 6.806160926818848, 0.9896228313446045, 0, 0)

        status = run_sextractor(self.source_dir, self.test_dir, self.test_fits_file_COPIED, checkimage_type=['BACKGROUND_RMS'])

        self.assertEqual(expected_status, status)

        if self.debug_print:
            print(glob(os.path.join(self.test_dir, '*')))

        self.expected_catalog_name = os.path.join(self.test_dir, 'example-sbig-e10_ldac.fits')
        self.assertTrue(os.path.exists(self.expected_catalog_name))
        hdulist = fits.open(self.expected_catalog_name)
        self.assertEqual(len(expected_hdus), len(hdulist))
        for i, hdu in enumerate(hdulist):
            self.assertEqual(expected_hdus[i], hdu.name)

        # Expected value is 982 lines of FITS header plus 1139 sources
        # (270 before DETECT_THRESH/ANALYSIS_THRESH 3.0 -> 1.2 sigma, fe1946d0)
        self.assertEqual(982, len(hdulist['LDAC_IMHEAD'].data[0][0]))
        tbl_data = hdulist['LDAC_OBJECTS'].data
        self.assertEqual(1139, len(tbl_data))
        assert_allclose(expected_row1, tbl_data[0], rtol=1e-6)
        hdulist.close()

        output_rms = os.path.join(self.test_dir, os.path.basename(self.test_fits_file.replace('.fits', '.rms.fits')))
        self.assertTrue(os.path.exists(output_rms))


class TestSwarpRunner(ExternalCodeUnitTest):
    def setUp(self):
        # Copying over some files to the temp directory to manipulate
        super(TestSwarpRunner, self).setUp()

        """example-sbig-e10.fits"""
        # This image has a 'L1ZP' keyword in the header
        shutil.copy(os.path.abspath(self.test_fits_file), self.test_dir)
        self.test_fits_file_COPIED = os.path.join(self.test_dir, os.path.basename(self.test_fits_file))

        """banzai_test_frame.fits.fz"""
        # This image DOES NOT have a 'L1ZP' keyword in the header
        self.test_banzai_comp_file = os.path.join(self.testfits_dir, 'banzai_test_frame.fits.fz')
        shutil.copy(os.path.abspath(self.test_banzai_comp_file), self.test_dir)
        self.test_banzai_comp_file_COPIED = os.path.join(self.test_dir, os.path.basename(self.test_banzai_comp_file))

        # Decompress
        funpack_fits_file(self.test_banzai_comp_file_COPIED, all_hdus=True)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, os.path.basename('banzai_test_frame.fits'))

        """banzai_test_frame.rms.fits"""
        shutil.copy(os.path.abspath(self.test_banzai_rms_file), self.test_dir)


        self.remove = True

    def test_setup_swarp_dir_bad_destdir(self):

        expected_status = -2

        status = setup_swarp_dir(self.source_dir, os.path.join('/usr/share/wibble'))

        self.assertEqual(expected_status, status)

    def test_setup_swarp_dir_bad_srcdir(self):

        expected_status = -1

        status = setup_swarp_dir('wibble', self.test_dir)

        self.assertEqual(expected_status, status)

    def test_setup_swarp_dir(self):

        expected_configs = default_swarp_config_files()
        expected_status = 0

        status = setup_swarp_dir(self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

        for config_file in expected_configs:
            test_file = os.path.join(self.test_dir, config_file)
            self.assertTrue(os.path.exists(test_file), msg=config_file + ' is missing')

    def test_badimages(self):

        expected_status = -3

        status = run_swarp(self.source_dir, self.test_dir, ["banana"])

        self.assertEqual(expected_status, status)

    def test_nonfits(self):

        expected_status = -5

        status = run_swarp(self.source_dir, self.test_dir, [self.test_GAIADR2_catalog])

        self.assertEqual(expected_status, status)

    def test_normalize_success(self):

        with fits.open(self.test_fits_file_COPIED) as hdulist:
            # Rename the 'PRIMARY' HDU to 'SCI'
            header = hdulist[0].header
            header['EXTNAME'] = 'SCI'
            hdulist.writeto(self.test_fits_file_COPIED, overwrite=True, checksum=True)

        expected_status = 0

        # Contains L1ZP keyword
        status = normalize([self.test_fits_file_COPIED], swarp_zp_key='L1ZP')
        self.assertEqual(expected_status, status)

        with fits.open(self.test_fits_file_COPIED) as hdulist:
            header = hdulist[0].header
            keylist = header.keys()

        self.assertTrue('L1ZP' in header, msg='L1ZP not in header')
        self.assertTrue('FLXSCALE' in header, msg='FLXSCALE not in header')
        self.assertTrue('FLXSCLZP' in header, msg='FLXSCLZP not in header')

    def test_normalize_fail(self):

        expected_status = -6

        # Does not contain L1ZP keyword
        status = normalize([self.test_banzai_file_COPIED], swarp_zp_key='L1ZP')
        self.assertEqual(expected_status, status)

        with fits.open(self.test_banzai_file_COPIED) as hdulist:
            header = hdulist['SCI'].header
            keylist = header.keys()

        self.assertTrue('L1ZP' not in header, msg='L1ZP is in header')
        self.assertTrue('FLXSCALE' not in header, msg='FLXSCALE is in header')
        self.assertTrue('FLXSCLZP' not in header, msg='FLXSCLZP is in header')

    def test_swarp_success(self):
        inlist = os.path.join(self.test_dir, 'images.in')
        inweight = os.path.join(self.test_dir, 'weight.in')

        expected_cmdline = f"./swarp -c swarp_neox.conf @{inlist} -BACK_SIZE 32 -IMAGEOUT_NAME reference.fits -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -WEIGHT_IMAGE @{inweight} -WEIGHTOUT_NAME reference.weight.fits -PROJECTION_TYPE TPV"

        with fits.open(self.test_banzai_file_COPIED) as hdulist:
            # Add in a 'L1ZP' keyword into the header
            header = hdulist['SCI'].header
            header['L1ZP'] = 24
            hdulist.writeto(self.test_banzai_file_COPIED, overwrite=True, checksum=True)

        cmdline = run_swarp(self.source_dir, self.test_dir, [self.test_banzai_file_COPIED], binary='./swarp', dbg=True)

        self.assertEqual(expected_cmdline, cmdline)

        expected_status = 0
        status = run_swarp(self.source_dir, self.test_dir, [self.test_banzai_file_COPIED], dbg=False)

        self.assertEqual(expected_status, status)
        self.assertTrue(os.path.exists(os.path.join(self.test_dir, "reference.weight.fits")))


class TestSwarpAlignRunner(ExternalCodeUnitTest):

    def test_make_ref_head(self):

        expected_headpath = os.path.join(self.test_dir, "example-sbig-e10_aligned_to_example-sbig-e10.head")

        headpath = make_ref_head(self.test_fits_file, self.test_fits_file, self.test_dir, expected_headpath)

        self.assertEqual(expected_headpath, headpath)

        with open(headpath, 'r') as h:
            head = h.read()

        self.assertTrue('NAXIS   =                    0' not in head, msg="NAXIS data is not valid.")
        self.assertTrue('NAXIS1' in head, msg="NAXIS data is not valid.")
        self.assertTrue('NAXIS2' in head, msg="NAXIS data is not valid.")
        self.assertTrue('CRPIX1  =                  0.0' not in head, msg="WCS data is not valid.")
        self.assertTrue('CUNIT1' in head, msg="WCS data is not valid.")
        self.assertTrue('CTYPE1' in head, msg="WCS data is not valid.")

    def test_make_ref_head2(self):

        expected_headpath = os.path.join(self.test_dir, "banzai_test_frame_aligned_to_banzai_test_frame.head")

        headpath = make_ref_head(self.test_banzai_file, self.test_banzai_file, self.test_dir, expected_headpath)

        self.assertEqual(expected_headpath, headpath)

        with open(headpath, 'r') as h:
            head = h.read()

        self.assertTrue('NAXIS   =                    0' not in head, msg="NAXIS data is not valid.")
        self.assertTrue('NAXIS1' in head, msg="NAXIS data is not valid.")
        self.assertTrue('NAXIS2' in head, msg="NAXIS data is not valid.")
        self.assertTrue('CRPIX1  =                  0.0' not in head, msg="WCS data is not valid.")
        self.assertTrue('CUNIT1' in head, msg="WCS data is not valid.")
        self.assertTrue('CTYPE1' in head, msg="WCS data is not valid.")

    def test_make_ref_head3(self):

        expected_headpath = os.path.join(self.test_dir, "banzai_test_frame.rms_aligned_to_banzai_test_frame.rms.head")

        headpath = make_ref_head(self.test_banzai_rms_file, self.test_banzai_rms_file, self.test_dir, expected_headpath)

        self.assertEqual(expected_headpath, headpath)

        with open(headpath, 'r') as h:
            head = h.read()

        self.assertTrue('NAXIS   =                    0' not in head, msg="NAXIS data is not valid.")
        self.assertTrue('NAXIS1' in head, msg="NAXIS data is not valid.")
        self.assertTrue('NAXIS2' in head, msg="NAXIS data is not valid.")
        self.assertTrue('CRPIX1  =                  0.0' not in head, msg="WCS data is not valid.")
        self.assertTrue('CUNIT1' in head, msg="WCS data is not valid.")
        self.assertTrue('CTYPE1' in head, msg="WCS data is not valid.")

    def test_setup_swarp_dir_bad_destdir(self):

        expected_status = -2

        status = setup_swarp_dir(self.source_dir, os.path.join('/usr/share/wibble'))

        self.assertEqual(expected_status, status)

    def test_setup_swarp_dir_bad_srcdir(self):

        expected_status = -1

        status = setup_swarp_dir('wibble', self.test_dir)

        self.assertEqual(expected_status, status)

    def test_setup_swarp_dir(self):

        expected_configs = default_swarp_config_files()
        expected_status = 0

        status = setup_swarp_dir(self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

        for config_file in expected_configs:
            test_file = os.path.join(self.test_dir, config_file)
            self.assertTrue(os.path.exists(test_file), msg=config_file + ' is missing')

    def bad_ref(self):
        expected_status = -4

        status = run_swarp_align('banana', self.test_fits_file, self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

    def bad_sci(self):
        expected_status = -5

        status = run_swarp_align(self.test_fits_file, 'banana', self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

    def test_swarp_align_success(self):

        outname = os.path.join(self.test_dir, "example-sbig-e10_aligned_to_example-sbig-e10.fits")
        weightname = outname.replace('.fits', '.weight.fits')
        headname = outname.replace('.fits', '.head')

        expected_cmdline = f"./swarp -c swarp_neox.conf {self.test_fits_file} -BACK_SIZE 32 -IMAGEOUT_NAME {outname} -NTHREADS 1 -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -SUBTRACT_BACK N -WEIGHTOUT_NAME {weightname} -WEIGHT_TYPE NONE -COMBINE_TYPE CLIPPED -PROJECTION_TYPE TPV"
        cmdline = run_swarp_align(self.test_fits_file, self.test_fits_file, self.source_dir, self.test_dir, outname, binary='./swarp', dbg=True)

        self.maxDiff = None
        self.assertEqual(expected_cmdline, cmdline)

        expected_status = 0
        status = run_swarp_align(self.test_fits_file, self.test_fits_file, self.source_dir, self.test_dir, outname, dbg=False)

        self.assertEqual(expected_status, status)

        self.assertTrue(os.path.exists(outname))
        self.assertTrue(os.path.exists(weightname))
        self.assertTrue(os.path.exists(headname))


class TestHotpantsRunner(ExternalCodeUnitTest):
    def setUp(self):
        super(TestHotpantsRunner, self).setUp()

        # needs to modify the original image when running sextractor
        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')

        # hotpants requires a reference rms image in the dest_dir
        shutil.copy(os.path.abspath(self.test_banzai_rms_file), self.test_dir)

        # Disable anything below CRITICAL level
        logging.disable(logging.CRITICAL)

        self.remove = True

    def test_no_ref(self):
        expected_status = -4

        status = determine_hotpants_options("banana", self.test_fits_file, self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

    def test_no_sci(self):
        expected_status = -5

        status = determine_hotpants_options(self.test_fits_file, "banana", self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

    def test_no_ref_rms(self):
        # This would also catch return code -7 since it's the same image
        # Return codes -8 and -9 are not easy to replicate
        expected_status = -6

        self.test_banzai_rms_file = os.path.join(self.test_dir, os.path.basename(self.test_banzai_rms_file))
        os.remove(self.test_banzai_rms_file)

        status = determine_hotpants_options(self.test_banzai_file_COPIED, self.test_banzai_file_COPIED, self.source_dir, self.test_dir)

        self.assertEqual(expected_status, status)

    def test_cmdline(self):
        bkgsub = os.path.join(self.test_dir, "banzai_test_frame.bkgsub.fits")
        aligned = os.path.join(self.test_dir, "banzai_test_frame_aligned_to_banzai_test_frame.fits")
        subtracted = os.path.join(self.test_dir, "banzai_test_frame.subtracted.fits")
        subtracted_rms = os.path.join(self.test_dir, "banzai_test_frame.subtracted.rms.fits")
        aligned_rms = os.path.join(self.test_dir, "banzai_test_frame.rms_aligned_to_banzai_test_frame.rms.fits")
        rms = os.path.join(self.test_dir, "banzai_test_frame.rms.fits")
        mask = os.path.join(self.test_dir, "banzai_test_frame.mask.fits")

        expected_cmdline = f"./hotpants -inim {bkgsub} -tmplim {aligned} -outim {subtracted} -tni {aligned_rms} -ini {rms} -oni {subtracted_rms} -imi {mask} -hki -n i -c t -v 0 -ft 10 -nft 0.264 -sft 0.5 -tu 57959 -iu 57959 -tl 43.892452606201175 -il -342.03351336669925 -nrx 3 -nry 3 -nsx 6.760000000000001 -nsy 6.793333333333333 -r 10.0 -rss 25.0 -fin 223.60679774997897"
        cmdline = run_hotpants(self.test_banzai_file_COPIED, self.test_banzai_file_COPIED, self.source_dir, self.test_dir, binary='./hotpants', dbg=True, dbgOptions=True)
        self.maxDiff=None
        self.assertEqual(expected_cmdline, cmdline)

    def test_success(self):

        expected_status = 0

        status = run_hotpants(self.test_banzai_file_COPIED, self.test_banzai_file_COPIED, self.source_dir, self.test_dir, dbg=False, dbgOptions=True)

        self.assertEqual(expected_status, status)

        outname = os.path.join(self.test_dir, "banzai_test_frame.subtracted.fits")

        self.assertTrue(os.path.exists(outname))
        self.assertTrue(os.path.exists(outname.replace('.fits', '.rms.fits')))

        with fits.open(outname) as hdul:
            header = hdul[0].header
            data = hdul[0].data

        self.assertTrue('HOTPanTS', header.get('SOFTNAME', ''))
        self.assertTrue('TEMPLATE', header.get('CONVOL00', ''))
        self.assertTrue('0.9932  ', header.get('KSUM00', ''))
        # Regression values for the self-subtraction with the saturation mask in place
        assert_allclose(-194.71317, data[400, 400], rtol=1e-5)
        assert_allclose(17.454716, data[640, 30], rtol=1e-5)


class TestFindOrbRunner(ExternalCodeUnitTest):

    # These test use a fake binary name and set dbg=True to echo the generated
    # command line rather than actually executing the real find_orb code.
    @skipIf(True, 'FindOrb is still Broken')
    def test_sitecode_default(self):
        eph_time = datetime(2018, 4, 20)

        # expected_status = "fo_console {} -z -c -q -C 500 -e new.ephem -tE2018-04-21".format(self.test_obs_file)
        expected_status = "fo_console {} -z -c -q -C 500 -tE2018-04-21".format(self.test_obs_file)

        status = run_findorb(self.source_dir, self.test_dir, self.test_obs_file, binary="fo_console", start_time=eph_time, dbg=True)

        self.assertEqual(expected_status, status)

    @skipIf(True, 'FindOrb is still Broken')
    def test_sitecode_T03(self):
        site_code = 'T03'
        eph_time = datetime(2018, 12, 31, 23, 59)

        # expected_status = "fo_console {} -z -c -q -C {} -e new.ephem -tE2019-01-01".format(self.test_obs_file, site_code)
        expected_status = "fo_console {} -z -c -q -C {} -tE2019-01-01".format(self.test_obs_file, site_code)

        status = run_findorb(self.source_dir, self.test_dir, self.test_obs_file, site_code, binary="fo_console", start_time=eph_time, dbg=True)

        self.assertEqual(expected_status, status)


class TestDetermineSExtOptions(ExternalCodeUnitTest):

    def setUp(self):
        super(TestDetermineSExtOptions, self).setUp()

        # Copy BANZAI test file to test_dir to allow mods
        self.test_banzai_file_COPIED = shutil.copy(self.test_banzai_file, self.test_dir)

        self.expected_catalog_name = os.path.join(self.test_dir, 'example-sbig-e10_ldac.fits')
        self.expected_ascii_catalog_name = os.path.join(self.test_dir, 'example-sbig-e10.cat')
        self.expected_banzai_catalog_name = os.path.join(self.test_dir, 'banzai_test_frame_ldac.fits')

        # Disable anything below CRITICAL level
        logging.disable(logging.CRITICAL)

    def test_badfile(self):
        expected_options = ''

        options = determine_sextractor_options(os.path.join(self.source_dir, 'scamp_neox.cfg'), self.test_dir)

        self.assertEqual(expected_options, options)

    def test_no_checkimages(self):
        # No checkimages
        expected_options = f'-GAIN 1.4 -PIXEL_SCALE 0.46692 -SATUR_LEVEL 41400 -CATALOG_NAME {self.expected_catalog_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_fits_file, self.test_dir)

        self.assertEqual(expected_options, options)

    def test_ascii_no_checkimages(self):
        # No checkimages
        expected_options = f'-GAIN 1.4 -PIXEL_SCALE 0.46692 -SATUR_LEVEL 41400 -CATALOG_NAME {self.expected_ascii_catalog_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_fits_file, self.test_dir, catalog_type='ASCII')

        self.assertEqual(expected_options, options)

    def test_asciihead_no_checkimages(self):
        # No checkimages
        expected_options = f'-GAIN 1.4 -PIXEL_SCALE 0.46692 -SATUR_LEVEL 41400 -CATALOG_NAME {self.expected_ascii_catalog_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_fits_file, self.test_dir, catalog_type='ASCII_HEAD')

        self.assertEqual(expected_options, options)

    def test_unknownhead_no_checkimages(self):
        # No checkimages
        expected_options = f'-GAIN 1.4 -PIXEL_SCALE 0.46692 -SATUR_LEVEL 41400 -CATALOG_NAME {self.expected_catalog_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_fits_file, self.test_dir, catalog_type='POTATO_HEAD')

        self.assertEqual(expected_options, options)

    def test_one_checkimage(self):
        # Single checkimage
        checkimage_name = os.path.join(self.test_dir, 'example-sbig-e10.rms.fits')
        expected_options = f'-GAIN 1.4 -PIXEL_SCALE 0.46692 -SATUR_LEVEL 41400 -CATALOG_NAME {self.expected_catalog_name} -CHECKIMAGE_TYPE BACKGROUND_RMS -CHECKIMAGE_NAME {checkimage_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_fits_file, self.test_dir, checkimage_type=['BACKGROUND_RMS'])

        self.assertEqual(expected_options, options)

    def test_multiple_checkimages(self):
        # Multiple checkimages
        rms_name = os.path.join(self.test_dir, 'example-sbig-e10.rms.fits')
        bkgsub_name = os.path.join(self.test_dir, 'example-sbig-e10.bkgsub.fits')
        expected_options = f'-GAIN 1.4 -PIXEL_SCALE 0.46692 -SATUR_LEVEL 41400 -CATALOG_NAME {self.expected_catalog_name} -CHECKIMAGE_TYPE BACKGROUND_RMS,-BACKGROUND -CHECKIMAGE_NAME {rms_name},{bkgsub_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_fits_file, self.test_dir, checkimage_type=['BACKGROUND_RMS', '-BACKGROUND'])

        self.assertEqual(expected_options, options)

    def test_multiple_checkimages2(self):
        # Multiple checkimages (REVERSED ORDER)
        rms_name = os.path.join(self.test_dir, 'example-sbig-e10.rms.fits')
        bkgsub_name = os.path.join(self.test_dir, 'example-sbig-e10.bkgsub.fits')
        expected_options = f'-GAIN 1.4 -PIXEL_SCALE 0.46692 -SATUR_LEVEL 41400 -CATALOG_NAME {self.expected_catalog_name} -CHECKIMAGE_TYPE -BACKGROUND,BACKGROUND_RMS -CHECKIMAGE_NAME {bkgsub_name},{rms_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_fits_file, self.test_dir, checkimage_type=['-BACKGROUND', 'BACKGROUND_RMS'])

        self.assertEqual(expected_options, options)

    def test_bad_checkimage(self):
        expected_status = -6

        status = determine_sextractor_options(self.test_fits_file, self.test_dir, checkimage_type=['banana'])

        self.assertEqual(expected_status, status)

    def test_banzai_no_secpix_no_checkimages(self):
        # Butcher the FITS header to make it look like a Sinistro frame
        with fits.open(self.test_banzai_file_COPIED, mode='update') as hdulist:
            header = hdulist[0].header
            header['gain'] = 1.0
            header['saturate'] = 128000
            header['maxlin'] = 120000
            new_scale = 0.389/3600.0
            header['cd1_1'] = -new_scale
            header['cd2_2'] = -new_scale
            hdulist.flush()

        # No checkimages
        expected_options = f'-GAIN 1.0 -PIXEL_SCALE 0.38903 -SATUR_LEVEL 120000 -CATALOG_NAME {self.expected_banzai_catalog_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_banzai_file_COPIED, self.test_dir)

        self.assertEqual(expected_options, options)

    def test_banzai_no_secpix_bad_maxlin_no_checkimages(self):
        # Butcher the FITS header to make it look like a Sinistro frame
        with fits.open(self.test_banzai_file_COPIED, mode='update') as hdulist:
            header = hdulist[0].header
            header['gain'] = 1.0
            header['saturate'] = 128000
            header['maxlin'] = 0.
            new_scale = 0.389/3600.0
            header['cd1_1'] = -new_scale
            header['cd2_2'] = -new_scale
            hdulist.flush()

        # No checkimages
        expected_options = f'-GAIN 1.0 -PIXEL_SCALE 0.38903 -SATUR_LEVEL 115200 -CATALOG_NAME {self.expected_banzai_catalog_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_banzai_file_COPIED, self.test_dir)

        self.assertEqual(expected_options, options)

    def test_banzai_no_secpix_bad_maxlin_saturate_no_checkimages(self):
        # Butcher the FITS header to make it look like a Sinistro frame
        with fits.open(self.test_banzai_file_COPIED, mode='update') as hdulist:
            header = hdulist[0].header
            header['gain'] = 1.0
            header['saturate'] = 0
            del(header['maxlin'])
            new_scale = 0.389/3600.0
            header['cd1_1'] = -new_scale
            header['cd2_2'] = -new_scale
            hdulist.flush()

        # No SATURATE or maxlin, should be default value
        expected_options = f'-GAIN 1.0 -PIXEL_SCALE 0.38903 -SATUR_LEVEL 65535 -CATALOG_NAME {self.expected_banzai_catalog_name} -BACK_SIZE 32'

        options = determine_sextractor_options(self.test_banzai_file_COPIED, self.test_dir)

        self.assertEqual(expected_options, options)


class TestDetermineSwarpOptions(ExternalCodeUnitTest):

    def setUp(self):
        super(TestDetermineSwarpOptions, self).setUp()

        self.maxDiff = None

    def test1(self):
        inweight = os.path.join(self.test_dir, 'weight.in')
        outname = "test_swarp_output.fits"

        expected_options = f'-BACK_SIZE 32 -IMAGEOUT_NAME test_swarp_output.fits -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -WEIGHT_IMAGE @{inweight} -WEIGHTOUT_NAME test_swarp_output.weight.fits -PROJECTION_TYPE TPV '

        options = determine_swarp_options(inweight, outname, self.test_dir)

        self.assertEqual(expected_options, options)

    def test_1m(self):
        inweight = os.path.join(self.test_dir, 'weight.in')
        outname = "reference_coj_fa99_rp_282.77_-25.31.fits"

        expected_options = f'-BACK_SIZE 32 -IMAGEOUT_NAME {outname} -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -WEIGHT_IMAGE @{inweight} -WEIGHTOUT_NAME {outname.replace(".fits","")}.weight.fits -PROJECTION_TYPE TPV '

        options = determine_swarp_options(inweight, outname, self.test_dir)

        self.assertEqual(expected_options, options)

    def test_2m_ogg(self):
        inweight = os.path.join(self.test_dir, 'weight.in')
        outname = "reference_ogg_ep04_rp_282.77_+25.31.fits"

        expected_options = f'-BACK_SIZE 32 -IMAGEOUT_NAME {outname} -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -WEIGHT_IMAGE @{inweight} -WEIGHTOUT_NAME {outname.replace(".fits","")}.weight.fits -PROJECTION_TYPE TAN '

        options = determine_swarp_options(inweight, outname, self.test_dir)

        self.assertEqual(expected_options, options)

    def test_2m_coj(self):
        inweight = os.path.join(self.test_dir, 'weight.in')
        outname = "reference_coj_ep07_rp_282.77_-25.31.fits"

        expected_options = f'-BACK_SIZE 32 -IMAGEOUT_NAME {outname} -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -WEIGHT_IMAGE @{inweight} -WEIGHTOUT_NAME {outname.replace(".fits","")}.weight.fits -PROJECTION_TYPE TAN '

        options = determine_swarp_options(inweight, outname, self.test_dir)

        self.assertEqual(expected_options, options)

class TestDetermineSwarpAlignOptions(ExternalCodeUnitTest):

    def setUp(self):
        super(TestDetermineSwarpAlignOptions, self).setUp()

        self.maxDiff = None

    def test1(self):
        outname = os.path.join(self.test_dir, "example-sbig-e10_aligned_to_example-sbig-e10.fits")
        weightname = outname.replace('.fits', '.weight.fits')

        expected_options = f'-BACK_SIZE 32 -IMAGEOUT_NAME {outname} -NTHREADS 1 -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -SUBTRACT_BACK N -WEIGHTOUT_NAME {weightname} -WEIGHT_TYPE NONE -COMBINE_TYPE CLIPPED -PROJECTION_TYPE TPV '

        options = determine_swarp_align_options(self.test_fits_file, self.test_fits_file, self.test_dir, outname)

        self.assertEqual(expected_options, options)

    def test_1m(self):
        outname = os.path.join(self.test_dir, "reference_coj_fa99-e92_aligned_to_coj1m042-fa99-e92.fits")
        weightname = outname.replace('.fits', '.weight.fits')

        expected_options = f'-BACK_SIZE 32 -IMAGEOUT_NAME {outname} -NTHREADS 1 -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -SUBTRACT_BACK N -WEIGHTOUT_NAME {weightname} -WEIGHT_TYPE NONE -COMBINE_TYPE CLIPPED -PROJECTION_TYPE TPV '

        options = determine_swarp_align_options(self.test_fits_file, self.test_fits_file, self.test_dir, outname)

        self.assertEqual(expected_options, options)

    def test_2m_coj(self):
        outname = os.path.join(self.test_dir, "reference_coj_ep99-e92_aligned_to_coj2m002-ep99-e92.fits")
        weightname = outname.replace('.fits', '.weight.fits')

        expected_options = f'-BACK_SIZE 32 -IMAGEOUT_NAME {outname} -NTHREADS 1 -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -SUBTRACT_BACK N -WEIGHTOUT_NAME {weightname} -WEIGHT_TYPE NONE -COMBINE_TYPE CLIPPED -PROJECTION_TYPE TAN '

        options = determine_swarp_align_options(self.test_fits_file, self.test_fits_file, self.test_dir, outname)

        self.assertEqual(expected_options, options)

    def test_2m_ogg(self):
        outname = os.path.join(self.test_dir, "reference_ogg_ep99-e92_aligned_to_ogg2m001-ep99-e92.fits")
        weightname = outname.replace('.fits', '.weight.fits')

        expected_options = f'-BACK_SIZE 32 -IMAGEOUT_NAME {outname} -NTHREADS 1 -VMEM_DIR {self.test_dir} -RESAMPLE_DIR {self.test_dir} -SUBTRACT_BACK N -WEIGHTOUT_NAME {weightname} -WEIGHT_TYPE NONE -COMBINE_TYPE CLIPPED -PROJECTION_TYPE TAN '

        options = determine_swarp_align_options(self.test_fits_file, self.test_fits_file, self.test_dir, outname)

        self.assertEqual(expected_options, options)


class TestDetermineHotpantsOptions(ExternalCodeUnitTest):
    def setUp(self):
        super(TestDetermineHotpantsOptions, self).setUp()

        # needs to modify the original image when running sextractor
        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')

        # hotpants requires a reference rms image in the dest_dir
        shutil.copy(os.path.abspath(self.test_banzai_rms_file), self.test_dir)


        self.remove = True

    def test1(self):
        bkgsub = os.path.join(self.test_dir, "banzai_test_frame.bkgsub.fits")
        aligned = os.path.join(self.test_dir, "banzai_test_frame_aligned_to_banzai_test_frame.fits")
        subtracted = os.path.join(self.test_dir, "banzai_test_frame.subtracted.fits")
        subtracted_rms = os.path.join(self.test_dir, "banzai_test_frame.subtracted.rms.fits")
        aligned_rms = os.path.join(self.test_dir, "banzai_test_frame.rms_aligned_to_banzai_test_frame.rms.fits")
        rms = os.path.join(self.test_dir, "banzai_test_frame.rms.fits")
        mask = os.path.join(self.test_dir, "banzai_test_frame.mask.fits")

        expected_options = f"-inim {bkgsub} -tmplim {aligned} -outim {subtracted} -tni {aligned_rms} -ini {rms} -oni {subtracted_rms} -imi {mask} -hki -n i -c t -v 0 " \
                           f"-ft 10 -nft 0.264 -sft 0.5 -tu 57959 -iu 57959 -tl 43.892452606201175 -il -342.03351336669925 -nrx 3 -nry 3 -nsx 6.760000000000001 -nsy 6.793333333333333 -r 10.0 -rss 25.0 -fin 223.60679774997897"

        options = determine_hotpants_options(self.test_banzai_file_COPIED, self.test_banzai_file_COPIED, self.source_dir, self.test_dir, dbgOptions=True)

        self.maxDiff = None
        self.assertEqual(expected_options, options)

    def test_red_level_incremented(self):
        sci = os.path.join(self.test_dir, 'banzai_test_frame-e92.fits')
        shutil.copy(self.test_banzai_file_COPIED, sci)
        shutil.copy(self.test_banzai_rms_file, os.path.join(self.test_dir, 'banzai_test_frame-e92.rms.fits'))
        expected_outim = os.path.join(self.test_dir, 'banzai_test_frame-e93.fits')
        expected_oni = os.path.join(self.test_dir, 'banzai_test_frame-e93.rms.fits')

        options = determine_hotpants_options(sci, sci, self.source_dir, self.test_dir, dbgOptions=True)

        tokens = options.split()
        self.assertEqual(expected_outim, tokens[tokens.index('-outim') + 1])
        self.assertEqual(expected_oni, tokens[tokens.index('-oni') + 1])


class TestDetermineMTDLINKOptions(ExternalCodeUnitTest):

    def test_nofile(self):
        expected_options = '-paramfile mtdi.lcogt.param -CPUTIME 1600 -MAXMISSES 3 -FILTER_PA 255.0 -FILTER_DELTAPA 10.0 -FILTER_MINRATE 0.38 -FILTER_MAXRATE 0.40'

        param_file = 'mtdi.lcogt.param'

        pa_rate_dict = {    'filter_pa': 255.0,
                            'filter_deltapa': 10.0,
                            'filter_minrate': 0.38,
                            'filter_maxrate': 0.4,
                        }

        options = determine_mtdlink_options(8, param_file, pa_rate_dict)

        self.assertEqual(expected_options, options)

    def test_badfile(self):
        expected_options = '-paramfile mtdi.lcogt.param -CPUTIME 1600 -MAXMISSES 3 -FILTER_PA 255.0 -FILTER_DELTAPA 10.0 -FILTER_MINRATE 0.38 -FILTER_MAXRATE 0.40'

        param_file = 'mtdi.lcogt.param'

        pa_rate_dict = {    'filter_pa': 255.0,
                            'filter_deltapa': 10.0,
                            'filter_minrate': 0.38,
                            'filter_maxrate': 0.4,
                        }

        options = determine_mtdlink_options(8, param_file, pa_rate_dict)

        self.assertEqual(expected_options, options)

    def test1(self):
        expected_options = '-paramfile mtdi.lcogt.param -CPUTIME 1600 -MAXMISSES 3 -FILTER_PA 255.0 -FILTER_DELTAPA 10.0 -FILTER_MINRATE 0.38 -FILTER_MAXRATE 0.40'

        param_file = 'mtdi.lcogt.param'

        pa_rate_dict = {    'filter_pa': 255.0,
                            'filter_deltapa': 10.0,
                            'filter_minrate': 0.38,
                            'filter_maxrate': 0.4,
                        }

        options = determine_mtdlink_options(8, param_file, pa_rate_dict)

        self.assertEqual(expected_options, options)


class TestRedLevelFromFilename(SimpleTestCase):

    def test_lco_frame(self):
        self.assertEqual(92, red_level_from_filename('/data/cpt1m010-fa16-20260712-0069-e92.fits', 91))

    def test_check_image(self):
        self.assertEqual(92, red_level_from_filename('cpt1m010-fa16-20260712-0069-e92.rms.fits', 91))

    def test_chisel_suffix(self):
        self.assertEqual(91, red_level_from_filename('tfn1m014-fa20-20221104-0207-e91-chisel.fits', 93))

    def test_output_suffix(self):
        self.assertEqual(10, red_level_from_filename('/tmp/tmp_neox_x/example-sbig-e10_output.fits', 91))

    def test_dia_frame(self):
        self.assertEqual(93, red_level_from_filename('coj2m0-hotpants-test-e93.fits', 93))

    def test_swope_frame_uses_default(self):
        self.assertEqual(71, red_level_from_filename('rccd1234c3.fits', 71))

    def test_directory_tag_ignored(self):
        self.assertEqual(91, red_level_from_filename('/data/foo-e92/rccd1234c3.fits', 91))


class TestUpdateFITSWCS(TestCase):

    def setUp(self):

        self.test_fits_file = os.path.abspath(os.path.join('photometrics', 'tests', 'example-sbig-e10.fits'))
        self.test_banzai_file = os.path.abspath(os.path.join('photometrics', 'tests', 'banzai_test_frame.fits'))
        self.test_scamp_headfile = os.path.abspath(os.path.join('photometrics', 'tests', 'example_scamp.head'))
        self.test_scamp_xml = os.path.join('photometrics', 'tests', 'example_scamp.xml')
        self.test_externscamp_headfile = os.path.join('photometrics', 'tests', 'example_externcat_scamp.head')
        self.test_externcat_xml = os.path.join('photometrics', 'tests', 'example_externcat_scamp.xml')
        self.test_externscamp_TPV_headfile = os.path.join('photometrics', 'tests', 'example_externcat_scamp_tpv.head')
        self.test_externcat_TPV_xml = os.path.join('photometrics', 'tests', 'example_externcat_scamp_tpv.xml')
        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.fits_file_output = os.path.abspath(os.path.join(self.test_dir, 'example-sbig-e10_output.fits'))
        self.banzai_file_output = os.path.abspath(os.path.join(self.test_dir, 'example-banzai-e92_output.fits'))

        self.precision = 7
        self.debug_print = False
        self.remove = True

    def tearDown(self):
        if self.remove:
            try:
                files_to_remove = glob(os.path.join(self.test_dir, '*'))
                for file_to_rm in files_to_remove:
                    os.remove(file_to_rm)
            except OSError:
                print("Error removing files in temporary test directory", self.test_dir)
            try:
                os.rmdir(self.test_dir)
                if self.debug_print: print("Removed", self.test_dir)
            except OSError:
                print("Error removing temporary test directory", self.test_dir)

    def test_read_FITS_header(self):

        expected_object = 'S509435'

        hdu_number = 0
        header = fits.getheader(self.test_fits_file, hdu_number)
        object_val = header['OBJECT']

        self.assertEqual(expected_object, object_val)

    def test_read_SCAMP_header(self):

        test_scamp_file = open(self.test_scamp_headfile, 'r')

        expected_radesys_value = " 'ICRS    '           "

        for i in range(1, 100):
            line = test_scamp_file.readline()
            if 'RADESYS' in line:
                radesys_value = line[9:31]

        test_scamp_file.close()

        self.assertEqual(expected_radesys_value, radesys_value)

    def test_update_FITS_WCS_missing_FITS(self):
        expected_status = -1
        expected_header = None

        status, new_header = updateFITSWCS('wibble.fits', self.test_scamp_headfile, self.test_scamp_xml, self.fits_file_output)

        self.assertEqual(expected_status, status)
        self.assertEqual(expected_header, new_header)

    def test_update_FITS_WCS_missing_scamp_xml(self):
        expected_status = -2
        expected_header = None

        status, new_header = updateFITSWCS(self.test_fits_file, self.test_scamp_headfile, 'wibble.xml', self.fits_file_output)

        self.assertEqual(expected_status, status)
        self.assertEqual(expected_header, new_header)

    def test_update_FITS_WCS_missing_scamp_head(self):
        expected_status = -3
        expected_header = None

        status, new_header = updateFITSWCS(self.test_fits_file, 'wibble.head', self.test_scamp_xml, self.fits_file_output)

        self.assertEqual(expected_status, status)
        self.assertEqual(expected_header, new_header)

    def test_update_FITS_WCS(self):

        status, new_header = updateFITSWCS(self.test_fits_file, self.test_scamp_headfile, self.test_scamp_xml, self.fits_file_output)

        self.assertEqual(status, 0)

        expected = {
                     'crval1' : 2.155048059444E+02, 'crval2' : -3.960612040000E+01,
                     'crpix1' : 2.047592457311E+03, 'crpix2' : 2.048419571848E+03,
                     'cd1_1'  : 1.082433886779E-04,  'cd1_2' : 6.824629998000E-07,
                     'cd2_1'  : 7.053875928440E-07,  'cd2_2' : -1.082408809463E-04,
                     'secpix' : 0.389669,
                     'wcssolvr' : 'SCAMP-2.0.4',
                     'wcsrfcat' : '<Vizier/aserver.cgi?ucac4@cds>',
                     'wcsimcat' : 'ldac_test_catalog.fits',
                     'wcsnref' : 606, 'wcsmatch' : 64,
                     'wccattyp' : 'UCAC4@CDS',
                     'wcsrdres' : '0.21947/0.20434',
                     'wcsdelra' : -2.4999998400403456, 'wcsdelde' : 1.8000000000085947,
                     'wcserr' : 0,
                     'cunit1' : 'deg', 'cunit2' : 'deg'
                    }

        hdu_number = 0
        header = fits.getheader(self.fits_file_output, hdu_number)

        for key in expected:
            if type(expected[key]) == str:
                self.assertEqual(expected[key], header[key], msg="Failure on {}".format(key))
            else:
                self.assertAlmostEqual(expected[key], header[key], self.precision, msg="Failure on {}".format(key))

    def test_update_FITS_WCS_newer_SCAMP(self):

        # Make copy of header file, modify version number and writeout
        shutil.copy(self.test_scamp_headfile, self.test_dir)
        test_scamp_headfile = os.path.join(self.test_dir, os.path.basename(self.test_scamp_headfile))
        with open(test_scamp_headfile, 'r') as in_fh:
            header_lines = in_fh.readlines()
        test_scamp_headfile = test_scamp_headfile.replace('_scamp', '_newscamp')
        with open(test_scamp_headfile, 'w') as out_fh:
            for line in header_lines:
                if 'HISTORY' in line:
                    line = line.replace('2.0.4', '2.10.0')
                out_fh.write(line)

        status, new_header = updateFITSWCS(self.test_fits_file, test_scamp_headfile, self.test_scamp_xml, self.fits_file_output)

        self.assertEqual(status, 0)

        expected = {
                     'crval1' : 2.155048059444E+02, 'crval2' : -3.960612040000E+01,
                     'crpix1' : 2.047592457311E+03, 'crpix2' : 2.048419571848E+03,
                     'cd1_1'  : 1.082433886779E-04,  'cd1_2' : 6.824629998000E-07,
                     'cd2_1'  : 7.053875928440E-07,  'cd2_2' : -1.082408809463E-04,
                     'secpix' : 0.389669,
                     'wcssolvr' : 'SCAMP-2.10.0',
                     'wcsrfcat' : '<Vizier/aserver.cgi?ucac4@cds>',
                     'wcsimcat' : 'ldac_test_catalog.fits',
                     'wcsnref' : 606, 'wcsmatch' : 64,
                     'wccattyp' : 'UCAC4@CDS',
                     'wcsrdres' : '0.21947/0.20434',
                     'wcsdelra' : -2.4999998400403456, 'wcsdelde' : 1.8000000000085947,
                     'wcserr' : 0,
                     'cunit1' : 'deg', 'cunit2' : 'deg'
                    }

        hdu_number = 0
        header = fits.getheader(self.fits_file_output, hdu_number)

        for key in expected:
            if type(expected[key]) == str:
                self.assertEqual(expected[key], header[key], msg="Failure on {}".format(key))
            else:
                self.assertAlmostEqual(expected[key], header[key], self.precision, msg="Failure on {}".format(key))

    def test_update_FITS_WCS_GAIADR2(self):

        status, new_header = updateFITSWCS(self.test_banzai_file, self.test_externscamp_headfile, self.test_externcat_xml, self.banzai_file_output)

        self.assertEqual(status, 0)

        expected = {
                     'crval1' : 2.729538337947E+02, 'crval2' : 1.279735388650E+00,
                     'crpix1' : 7.621032903029E+02, 'crpix2' : 5.105117960168E+02,
                     'cd1_1'  : -1.024825024633E-06, 'cd1_2' : 3.162727554070E-04,
                     'cd2_1'  : -3.162997037181E-04, 'cd2_2' : -1.075429228793E-06,
                     'secpix' : 1.13853,
                     'wcssolvr' : 'SCAMP-2.0.4',
                     'wcsrfcat' : 'GAIA-DR2.cat',
                     'wcsimcat' : 'tfn0m414-kb99-20180529-0202-e91_ldac.fits',
                     'wcsnref' : 280, 'wcsmatch' : 106,
                     'wccattyp' : 'GAIA-DR2@CDS',
                     'wcsrdres' : '0.31469/0.30167', # ASTRRMS1*3600/ASTRRMS2*3600 from .head file
                     'wcsdelra' : -2.9999761199633213,
                     'wcsdelde' : 2.4000000119997367,
                     'wcserr' : 0,
                     'cunit1' : 'deg',
                     'cunit2' : 'deg'
                    }

        hdu_number = 0
        header = fits.getheader(self.banzai_file_output, hdu_number)

        for key in expected:
            if type(expected[key]) == str:
                self.assertEqual(expected[key], header[key], msg="Failure on {}".format(key))
            else:
                self.assertAlmostEqual(expected[key], header[key], self.precision, msg="Failure on {}".format(key))

    def test_update_FITS_WCS_GAIADR2_new_header(self):

        status, new_header = updateFITSWCS(self.test_banzai_file, self.test_externscamp_headfile, self.test_externcat_xml, self.banzai_file_output)

        self.assertEqual(status, 0)

        expected = {
                     'pcrecipe' : 'BANZAI', 'pprecipe' : 'NEOEXCHANGE',
                     'crval1' : 2.729538337947E+02, 'crval2' : 1.279735388650E+00,
                     'crpix1' : 7.621032903029E+02, 'crpix2' : 5.105117960168E+02,
                     'cd1_1'  : -1.024825024633E-06, 'cd1_2' : 3.162727554070E-04,
                     'cd2_1'  : -3.162997037181E-04, 'cd2_2' : -1.075429228793E-06,
                     'secpix' : 1.13853,
                     'wcssolvr' : 'SCAMP-2.0.4',
                     'wcsrfcat' : 'GAIA-DR2.cat',
                     'wcsimcat' : 'tfn0m414-kb99-20180529-0202-e91_ldac.fits',
                     'wcsnref'  : 280, 'wcsmatch' : 106,
                     'wccattyp' : 'GAIA-DR2@CDS',
                     'wcsrdres' : '0.31469/0.30167', # ASTRRMS1*3600/ASTRRMS2*3600 from .head file
                     'wcsdelra' : -2.9999761199633213, 'wcsdelde' : 2.4000000119997367,
                     'wcserr' : 0,
                     'cunit1' : 'deg', 'cunit2' : 'deg'
                    }

        for key in expected:
            if type(expected[key]) == str:
                self.assertEqual(expected[key], new_header[key], msg="Failure on {}".format(key))
            else:
                self.assertAlmostEqual(expected[key], new_header[key], self.precision, msg="Failure on {}".format(key))

    def test_update_FITS_WCS_GAIADR2_TPV_new_header(self):

        status, new_header = updateFITSWCS(self.test_banzai_file, self.test_externscamp_TPV_headfile, self.test_externcat_TPV_xml, self.banzai_file_output)

        self.assertEqual(status, 0)

        expected = { 'crval1' : 2.729538337947E+02, 'crval2' : 1.279735388650E+00,
                     'crpix1' : 7.620000000000E+02, 'crpix2' : 5.105000000000E+02,
                     'cd1_1'  : -1.083049787920E-06, 'cd1_2' : 3.162568176201E-04,
                     'cd2_1'  : -3.162568176201E-04, 'cd2_2' : -1.083049787920E-06,
                     'pv1_0'  : -3.493949558753E-05,
                     'pv1_1'  :  9.990845948728E-01,
                     'pv1_2'  :  5.944161242327E-04,
                     'pv1_4'  :  1.641289702411E-03,
                     'pv1_5'  :  2.859739464233E-03,
                     'pv1_6'  : -8.338448819528E-05,
                     'pv1_7'  :  4.778142218367E-02,
                     'pv1_8'  : -3.120516918032E-02,
                     'pv1_9'  :  1.005901992058E-02,
                     'pv1_10' : -1.475386390540E-02,
                     'pv2_0'  :  1.238320321566E-04,
                     'pv2_1'  :  9.992102543642E-01,
                     'pv2_2'  :  2.505722546811E-04,
                     'pv2_4'  : -1.613190458709E-03,
                     'pv2_5'  : -3.765739615064E-03,
                     'pv2_6'  : -6.917769250557E-03,
                     'pv2_7'  :  2.493514752913E-02,
                     'pv2_8'  :  1.947400823739E-02,
                     'pv2_9'  :  2.222081573598E-02,
                     'pv2_10' : -2.704416488002E-02,
                     'secpix' : 1.13853,
                     'wcssolvr' : 'SCAMP-2.0.4',
                     'wcsrfcat' : 'GAIA-DR2_228.33+38.40_43.3488mx29.0321m.cat',
                     'wcsimcat' : 'tfn0m414-kb99-20180529-0202-e91_ldac.fits',
                     'wcsnref' : 280, 'wcsmatch' : 103, 'wccattyp' : 'GAIA-DR2@CDS',
                     'wcsrdres' : '0.30803/0.34776', # ASTRRMS1*3600/ASTRRMS2*3600 from .head file
                     'wcsdelra' : -2.9999761199633213, 'wcsdelde' : 2.4000000119997367,
                     'wcserr' : 0,
                     'cunit1' : 'deg', 'cunit2' : 'deg',
                     'ctype1' : 'RA---TPV', 'ctype2' : 'DEC--TPV',
                     'pcrecipe' : 'BANZAI', 'pprecipe' : 'NEOEXCHANGE'
                    }
        expected_pv_comment = 'TPV distortion coefficient'

        for key in expected:
            if type(expected[key]) == str:
                self.assertEqual(expected[key], new_header[key], msg="Failure on {}".format(key))
            else:
                self.assertAlmostEqual(expected[key], new_header[key], self.precision, msg="Failure on {}".format(key))
                if 'pv1_' in key or 'pv2_' in key:
                    self.assertEqual(expected_pv_comment, new_header.comments[key])
                else:
                    self.assertNotEqual(expected_pv_comment, new_header.comments[key])

    def test_update_FITS_WCS_no_refcat_epoch(self):

        # Reference catalog without an epoch in its name: no WCSREPOC keyword
        status, new_header = updateFITSWCS(self.test_banzai_file, self.test_externscamp_TPV_headfile, self.test_externcat_TPV_xml, self.banzai_file_output)

        self.assertEqual(status, 0)
        self.assertNotIn('WCSREPOC', new_header)

    def test_update_FITS_WCS_refcat_epoch(self):

        xml_file = os.path.join(self.test_dir, 'scamp_epoch.xml')
        with open(self.test_externcat_TPV_xml, 'r') as fp:
            xml_text = fp.read()
        xml_text = xml_text.replace('GAIA-DR2_228.33+38.40_43.3488mx29.0321m.cat', 'GAIA-DR3_228.33+38.40_43.3488mx29.0321m_2026.5271.cat')
        with open(xml_file, 'w') as fp:
            fp.write(xml_text)

        status, new_header = updateFITSWCS(self.test_banzai_file, self.test_externscamp_TPV_headfile, xml_file, self.banzai_file_output)

        self.assertEqual(status, 0)
        self.assertEqual('GAIA-DR3_228.33+38.40_43.3488mx29.0321m_2026.5271.cat', new_header['WCSRFCAT'])
        self.assertEqual('GAIA-DR3@CDS', new_header['WCCATTYP'])
        self.assertEqual(2026.5271, new_header['WCSREPOC'])
        self.assertEqual('Epoch of astrom ref catalog (Julian yr, TT)', new_header.comments['WCSREPOC'])
        # Check the keyword made it into the file on disk as well
        with fits.open(self.banzai_file_output) as hdulist:
            self.assertEqual(2026.5271, hdulist[0].header['WCSREPOC'])


    def test_update_FITS_WCS_GAIA_DR4(self):

        xml_file = os.path.join(self.test_dir, 'scamp_dr4.xml')
        with open(self.test_externcat_TPV_xml, 'r') as fp:
            xml_text = fp.read()
        xml_text = xml_text.replace('GAIA-DR2_228.33+38.40_43.3488mx29.0321m.cat', 'GAIA-DR4_228.33+38.40_43.3488mx29.0321m_2026.5271.cat')
        with open(xml_file, 'w') as fp:
            fp.write(xml_text)

        status, new_header = updateFITSWCS(self.test_banzai_file, self.test_externscamp_TPV_headfile, xml_file, self.banzai_file_output)

        self.assertEqual(status, 0)
        self.assertEqual('GAIA-DR4_228.33+38.40_43.3488mx29.0321m_2026.5271.cat', new_header['WCSRFCAT'])
        # Fetched from the ESA Gaia archive, not Vizier at CDS
        self.assertEqual('GAIA-DR4@ESA', new_header['WCCATTYP'])
        self.assertEqual(2026.5271, new_header['WCSREPOC'])
        # The file on disk must read back as a fit against GAIA-DR4 at that epoch
        header, _ = get_header(self.banzai_file_output)
        self.assertEqual('GAIA-DR4', header['astrometric_catalog'])
        self.assertEqual(2026.5271, header['astrometric_epoch'])


class TestUpdateFITScalib(TestCase):

    def setUp(self):

        self.test_banzai_file = os.path.abspath(os.path.join('photometrics', 'tests', 'banzai_test_frame.fits'))

        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')

        # Need to copy files as we're modifying them. Example does not have existing L1ZP etc
        self.banzai_file_output = os.path.abspath(os.path.join(self.test_dir, 'example-banzai-e92_output.fits'))
        shutil.copy(self.test_banzai_file, self.banzai_file_output)

        self.test_header, self.test_cattype = get_header(self.banzai_file_output)

        self.precision = 7
        self.debug_print = False
        self.remove = True

        # Disable anything below CRITICAL level
        logging.disable(logging.CRITICAL)

    def tearDown(self):
        if self.remove:
            try:
                files_to_remove = glob(os.path.join(self.test_dir, '*'))
                for file_to_rm in files_to_remove:
                    os.remove(file_to_rm)
            except OSError:
                print("Error removing files in temporary test directory", self.test_dir)
            try:
                os.rmdir(self.test_dir)
                if self.debug_print: print("Removed", self.test_dir)
            except OSError:
                print("Error removing temporary test directory", self.test_dir)

    def test_missing_file(self):
        expected_status = (-1, None)

        status = updateFITScalib({}, '/foo/bar.fits')

        self.assertEqual(expected_status, status)

    def test_bad_type(self):
        expected_status = (-2, None)

        status = updateFITScalib({}, self.banzai_file_output, 'ASCII')

        self.assertEqual(expected_status, status)

    def test_new_l1zp(self):
        header = deepcopy(self.test_header)
        header['zeropoint'] = 28.01
        header['zeropoint_err'] = 0.012
        header['zeropoint_src'] = 'py_zp_cvc-V0.1'
        header['zeropoint_aperture_pixels'] = 6.0

        expected_status = 0
        expected_keywords = { 'zeropoint' : 'L1ZP',
                              'zeropoint_err' : 'L1ZPERR',
                              'zeropoint_src' : 'L1ZPSRC',
                              'zeropoint_aperture_pixels' : 'L1ZPAPER',
                            }

        status, new_header = updateFITScalib(header,  self.banzai_file_output)

        self.assertEqual(expected_status, status)

        for key, fits_keyword in expected_keywords.items():
            self.assertTrue(fits_keyword in new_header, "Failure on " + fits_keyword)
            self.assertEqual(header[key], new_header[fits_keyword])
        keywords = list(new_header.keys())
        self.assertEqual(keywords.index('L1ZPSRC') + 1, keywords.index('L1ZPAPER'))
        self.assertEqual('Radius of zeropoint aperture [pixels]', new_header.comments['L1ZPAPER'])

    def test_existing_l1zp(self):
        header = deepcopy(self.test_header)
        header['zeropoint'] = 28.01
        header['zeropoint_err'] = 0.012
        header['zeropoint_src'] = 'py_zp_cvc-V0.1'
        with fits.open(self.banzai_file_output, mode='update') as hdul:
            fits_header = hdul[0].header
            fits_header.set('L1ZP', 30.3, after='L1ELLIPA')
            fits_header.set('L1ZPERR', 0.003, after='L1ZP')
            hdul.flush()

        expected_status = 0
        expected_keywords = { 'zeropoint' : 'L1ZP',
                              'zeropoint_err' : 'L1ZPERR',
                              'zeropoint_src' : 'L1ZPSRC',
                            }

        status, new_header = updateFITScalib(header,  self.banzai_file_output)

        self.assertEqual(expected_status, status)

        for key, fits_keyword in expected_keywords.items():
            self.assertTrue(fits_keyword in new_header, "Failure on " + fits_keyword)
            self.assertEqual(header[key], new_header[fits_keyword])

    def test_new_l1zp_color(self):
        header = deepcopy(self.test_header)
        header['zeropoint'] = 28.01
        header['zeropoint_err'] = 0.012
        header['zeropoint_src'] = 'py_zp_cvc-V0.1'
        header['color_used'] = 'g-i'
        header['color'] = 0.1234
        header['color_err'] = 0.112

        expected_status = 0
        expected_keywords = { 'zeropoint' : 'L1ZP',
                              'zeropoint_err' : 'L1ZPERR',
                              'zeropoint_src' : 'L1ZPSRC',
                              'color_used' : 'L1COLORU',
                              'color' : 'L1COLOR',
                              'color_err' : 'L1COLERR',
                            }

        status, new_header = updateFITScalib(header,  self.banzai_file_output)

        self.assertEqual(expected_status, status)

        for key, fits_keyword in expected_keywords.items():
            self.assertTrue(fits_keyword in new_header, "Failure on " + fits_keyword)
            self.assertEqual(header[key], new_header[fits_keyword])

    def test_zero_color_values_are_written(self):
        """A constant-color calibration gives color_err=0.0 (and a fit can give color=0.0);
        these must overwrite any stale value in the file rather than being skipped as falsy"""
        header = deepcopy(self.test_header)
        header['zeropoint'] = 28.01
        header['zeropoint_err'] = 0.012
        header['zeropoint_src'] = 'py_zp_cvc-V0.1'
        header['color_used'] = 'N/A'
        header['color'] = 0.0
        header['color_err'] = 0.0
        with fits.open(self.banzai_file_output, mode='update') as hdul:
            hdul[0].header.set('L1COLOR', 0.1234, after='L1ELLIPA')
            hdul[0].header.set('L1COLERR', 0.112, after='L1COLOR')
            hdul.flush()

        status, new_header = updateFITScalib(header,  self.banzai_file_output)

        self.assertEqual(0, status)
        self.assertEqual(0.0, new_header['L1COLOR'])
        self.assertEqual(0.0, new_header['L1COLERR'])
        self.assertEqual('N/A', new_header['L1COLORU'])


class TestUpdateFITSdia(TestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix='tmp_neox_')

        # The e92 science frame and the e93 HOTPANTS output are modified so copy them
        self.sci_file = os.path.join(self.test_dir, 'coj2m0-hotpants-test-e92.fits')
        shutil.copy(os.path.abspath(os.path.join('photometrics', 'tests', 'banzai_test_frame.fits')), self.sci_file)
        self.dia_file = os.path.join(self.test_dir, 'coj2m0-hotpants-test-e93.fits')
        shutil.copy(os.path.abspath(os.path.join('photometrics', 'tests', 'hotpants_test_frame.fits')), self.dia_file)

        self.sci_calib = OrderedDict([('L1ZP', (28.012, 'Instrumental zeropoint [mag]')),
                                      ('L1ZPERR', (0.0123, 'Error on Instrumental zeropoint [mag]')),
                                      ('L1ZPSRC', ('py_zp_cvc-V0.1', 'Source of Instrumental zeropoint')),
                                      ('L1ZPAPER', (11.0, 'Radius of zeropoint aperture [pixels]')),
                                      ('L1COLORU', ('N/A', 'Color used for calibration')),
                                      ('L1COLOR', (0.0, 'Color coefficient [mag]')),
                                      ('L1COLERR', (0.0, 'Error on color coefficient [mag]')),
                                      ('L1PHTCAT', ('GAIA-DR3', 'Photometric catalog used'))])
        self.remove = True

        logging.disable(logging.CRITICAL)

    def tearDown(self):
        if self.remove:
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def _write_sci_calib(self):
        with fits.open(self.sci_file, mode='update') as hdul:
            for keyword, (value, comment) in self.sci_calib.items():
                hdul[0].header.set(keyword, value, comment, after='L1ELLIPA')

    def test_missing_file(self):
        status, header = updateFITSdia(os.path.join(self.test_dir, 'banana-e93.fits'))

        self.assertEqual(-1, status)
        self.assertIsNone(header)

    def test_missing_sci_file(self):
        status, header = updateFITSdia(self.dia_file, sci_file=os.path.join(self.test_dir, 'banana-e92.fits'))

        self.assertEqual(-2, status)
        self.assertIsNone(header)

    def test_rlevel_and_recipe(self):
        status, header = updateFITSdia(self.dia_file)

        self.assertEqual(0, status)
        self.assertEqual(93, header['RLEVEL'])
        self.assertEqual('NEOEXCHANGE DIA', header['PPRECIPE'])
        new_header = fits.getheader(self.dia_file)
        self.assertEqual(93, new_header['RLEVEL'])
        self.assertEqual('NEOEXCHANGE DIA', new_header['PPRECIPE'])
        self.assertNotIn('L1ZP', new_header)

    def test_e93_calibration_matches_e92(self):
        """The e93 inherits the stale e92 check-image calibration from HOTPANTS; after updateFITSdia it
        must carry the e92's own values, including the 0.0 ones"""
        self._write_sci_calib()
        with fits.open(self.dia_file, mode='update') as hdul:
            hdul[0].header.set('L1ZP', 27.5, 'Instrumental zeropoint [mag]', after='L1ELLIPA')
            hdul[0].header.set('L1ZPSRC', 'BANZAI', 'Source of Instrumental zeropoint', after='L1ZP')
            hdul[0].header.set('L1COLERR', 0.112, 'Error on color coefficient [mag]', after='L1ZPSRC')

        status, _ = updateFITSdia(self.dia_file, sci_file=self.sci_file)

        self.assertEqual(0, status)
        sci_header = fits.getheader(self.sci_file)
        new_header = fits.getheader(self.dia_file)
        for keyword, (value, comment) in self.sci_calib.items():
            self.assertEqual(sci_header[keyword], new_header[keyword], keyword)
            self.assertEqual(value, new_header[keyword], keyword)
            self.assertEqual(comment, new_header.comments[keyword], keyword)
        self.assertEqual(93, new_header['RLEVEL'])
        self.assertEqual('NEOEXCHANGE DIA', new_header['PPRECIPE'])
        self.assertEqual('i', new_header['PHOTNORM'])

    def test_sci_without_calibration_leaves_e93_unchanged(self):
        with fits.open(self.dia_file, mode='update') as hdul:
            hdul[0].header.set('L1ZP', 27.5, 'Instrumental zeropoint [mag]', after='L1ELLIPA')

        status, _ = updateFITSdia(self.dia_file, sci_file=self.sci_file)

        self.assertEqual(0, status)
        new_header = fits.getheader(self.dia_file)
        self.assertEqual(27.5, new_header['L1ZP'])
        self.assertNotIn('L1ZPERR', new_header)
        self.assertEqual(93, new_header['RLEVEL'])


class TestGetSCAMPXMLInfo(SimpleTestCase):

    def setUp(self):

        self.test_scamp_xml = os.path.join('photometrics', 'tests', 'example_scamp.xml')
        self.test_externcat_xml = os.path.join('photometrics', 'tests', 'example_externcat_scamp.xml')
        self.test_externcat_tpv_xml = os.path.join('photometrics', 'tests', 'example_externcat_scamp_tpv.xml')

        self.maxDiff = None

    def test_read(self):

        expected_results = { 'num_refstars' : 606,
                             'num_match'    : 64,
                             'wcs_refcat'   : '<Vizier/aserver.cgi?ucac4@cds>',
                             'wcs_refcat_epoch' : None,
                             'wcs_cattype'  : 'UCAC4@CDS',
                             'wcs_imagecat' : 'ldac_test_catalog.fits',
                             'pixel_scale'  : 0.389669,
                             'as_contrast'  : 22.7779,
                             'xy_contrast'  : 18.6967
                           }

        results = get_scamp_xml_info(self.test_scamp_xml)

        self.assertEqual(len(expected_results), len(results))
        for key in expected_results.keys():
            if key == 'pixel_scale' or 'contrast' in key:
                self.assertAlmostEqual(expected_results[key], results[key], 5)
            else:
                self.assertEqual(expected_results[key], results[key])

    def test_read_extern_cat(self):

        expected_results = { 'num_refstars' : 280,
                             'num_match'    : 106,
                             'wcs_refcat'   : 'GAIA-DR2.cat',
                             'wcs_refcat_epoch' : None,
                             'wcs_cattype'  : 'GAIA-DR2@CDS',
                             'wcs_imagecat' : 'tfn0m414-kb99-20180529-0202-e91_ldac.fits',
                             'pixel_scale'  : 1.13853,
                             'as_contrast'  : 20.1186,
                             'xy_contrast'  : 10.2858
                             }

        results = get_scamp_xml_info(self.test_externcat_xml)

        self.assertEqual(len(expected_results), len(results))
        for key in expected_results.keys():
            if key == 'pixel_scale' or 'contrast' in key:
                self.assertAlmostEqual(expected_results[key], results[key], 5)
            else:
                self.assertEqual(expected_results[key], results[key])

    def test_read_extern_cat_TPV(self):

        expected_results = { 'num_refstars' : 280,
                             'num_match'    : 103,
                             'wcs_refcat'   : 'GAIA-DR2_228.33+38.40_43.3488mx29.0321m.cat',
                             'wcs_refcat_epoch' : None,
                             'wcs_cattype'  : 'GAIA-DR2@CDS',
                             'wcs_imagecat' : 'tfn0m414-kb99-20180529-0202-e91_ldac.fits',
                             'pixel_scale'  : 1.13853,
                             'as_contrast'  : 20.1186,
                             'xy_contrast'  : 10.2858
                           }

        results = get_scamp_xml_info(self.test_externcat_tpv_xml)

        self.assertEqual(len(expected_results), len(results))
        for key in expected_results.keys():
            if key == 'pixel_scale' or 'contrast' in key:
                self.assertAlmostEqual(expected_results[key], results[key], 5)
            else:
                self.assertEqual(expected_results[key], results[key], "Failure on " + key)

    def test_read_extern_cat_epoch(self):

        # Reference catalog file name with the epoch the positions were propagated to
        test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        xml_file = os.path.join(test_dir, 'scamp_epoch.xml')
        with open(self.test_externcat_tpv_xml, 'r') as fp:
            xml_text = fp.read()
        xml_text = xml_text.replace('GAIA-DR2_228.33+38.40_43.3488mx29.0321m.cat', 'GAIA-DR3_228.33+38.40_43.3488mx29.0321m_2026.5271.cat')
        with open(xml_file, 'w') as fp:
            fp.write(xml_text)

        expected_results = { 'num_refstars' : 280,
                             'num_match'    : 103,
                             'wcs_refcat'   : 'GAIA-DR3_228.33+38.40_43.3488mx29.0321m_2026.5271.cat',
                             'wcs_refcat_epoch' : 2026.5271,
                             'wcs_cattype'  : 'GAIA-DR3@CDS',
                             'wcs_imagecat' : 'tfn0m414-kb99-20180529-0202-e91_ldac.fits',
                             'pixel_scale'  : 1.13853,
                             'as_contrast'  : 20.1186,
                             'xy_contrast'  : 10.2858
                           }

        results = get_scamp_xml_info(xml_file)
        shutil.rmtree(test_dir, ignore_errors=True)

        self.assertEqual(len(expected_results), len(results))
        for key in expected_results.keys():
            if key == 'pixel_scale' or 'contrast' in key:
                self.assertAlmostEqual(expected_results[key], results[key], 5)
            else:
                self.assertEqual(expected_results[key], results[key], "Failure on " + key)


    def test_read_extern_cat_GAIA_DR4(self):

        # GAIA-DR4 comes from the ESA Gaia archive, not Vizier at CDS
        test_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        xml_file = os.path.join(test_dir, 'scamp_dr4.xml')
        with open(self.test_externcat_tpv_xml, 'r') as fp:
            xml_text = fp.read()
        xml_text = xml_text.replace('GAIA-DR2_228.33+38.40_43.3488mx29.0321m.cat', 'GAIA-DR4_228.33+38.40_43.3488mx29.0321m_2026.5271.cat')
        with open(xml_file, 'w') as fp:
            fp.write(xml_text)

        results = get_scamp_xml_info(xml_file)
        shutil.rmtree(test_dir, ignore_errors=True)

        self.assertEqual('GAIA-DR4_228.33+38.40_43.3488mx29.0321m_2026.5271.cat', results['wcs_refcat'])
        self.assertEqual(2026.5271, results['wcs_refcat_epoch'])
        self.assertEqual('GAIA-DR4@ESA', results['wcs_cattype'])
        self.assertEqual(103, results['num_match'])


class TestReadMTDSFile(TestCase):

    def setUp(self):

        self.test_mtds_file = os.path.join('photometrics', 'tests', 'elp1m008-fl05-20160225-0095-e90.mtds')
        self.hdr_only_mtds_file = os.path.join('photometrics', 'tests', 'cpt1m013-kb76-20160505-0205-e11.mtds')

        self.maxDiff = None

        # Pylint can go to hell...
        self.dtypes =\
             {  'names' : ('det_number', 'frame_number', 'sext_number', 'jd_obs', 'ra', 'dec', 'x', 'y', 'mag', 'fwhm', 'elong', 'theta', 'rmserr', 'deltamu', 'area', 'score', 'velocity', 'sky_pos_angle', 'pixels_frame', 'streak_length'),
                'formats' : ('i4',       'i1',           'i4',          'f8',     'f8', 'f8', 'f4', 'f4', 'f4', 'f4',   'f4',    'f4',    'f4',     'f4',       'i4',   'f4',   'f4',       'f4',        'f4',           'f4')
             }

        # Map UserWarning to an exception for testing
        warnings.simplefilter('error', UserWarning)

    def test_no_file(self):

        expected_dets = {}

        dets = read_mtds_file('wibble')

        self.assertEqual(expected_dets, dets)

    def test_no_detections(self):

        expected_dets_dict = {  'version'   : 'DETSV2.0',
                                'num_frames': 6,
                                'frames' : [
                                            ('cpt1m013-kb76-20160505-0205-e11.fits', 2457514.335058),
                                            ('cpt1m013-kb76-20160505-0206-e11.fits', 2457514.336033),
                                            ('cpt1m013-kb76-20160505-0207-e10.fits', 2457514.336977),
                                            ('cpt1m013-kb76-20160505-0208-e10.fits', 2457514.337878),
                                            ('cpt1m013-kb76-20160505-0210-e10.fits', 2457514.339695),
                                            ('cpt1m013-kb76-20160505-0213-e11.fits', 2457514.342520),
                                           ],
                                'num_detections' : 0,
                                'detections': []
                             }

        dets = read_mtds_file(self.hdr_only_mtds_file)

        for key in expected_dets_dict.keys():
            if key == 'detections':
                self.assertEqual(len(expected_dets_dict[key]), len(dets[key]))
            else:
                self.assertEqual(expected_dets_dict[key], dets[key], msg="Failed on %s" % key)

    def test_read(self):

        expected_array = array([(1, 1, 3283, 2457444.656045, 10.924317, 39.27700, 2103.245, 2043.026, 19.26, 12.970, 1.764, -60.4, 0.27, 1.39, 34, 1.10, 0.497, 0.2, 9.0, 6.7),
                                (1, 2,    0, 2457444.657980, 10.924298, 39.27793, 2103.468, 2043.025,  0.00,  1.000, 1.000,   0.0, 0.27, 0.00,  0, 1.10, 0.497, 0.2, 9.0, 6.7),
                                (1, 3, 3409, 2457444.659923, 10.924271, 39.27887, 2104.491, 2043.034, 19.20, 11.350, 1.373, -57.3, 0.27, 1.38, 52, 1.10, 0.497, 0.2, 9.0, 6.7),
                                (1, 4, 3176, 2457444.661883, 10.924257, 39.27990, 2104.191, 2043.844, 19.01, 10.680, 1.163, -41.5, 0.27, 1.52, 52, 1.10, 0.497, 0.2, 9.0, 6.7),
                                (1, 5, 3241, 2457444.663875, 10.924237, 39.28087, 2104.365, 2043.982, 19.17, 12.940, 1.089, -31.2, 0.27, 1.27, 55, 1.10, 0.497, 0.2, 9.0, 6.7),
                                (1, 6, 3319, 2457444.665812, 10.924220, 39.28172, 2104.357, 2043.175, 18.82, 12.910, 1.254, -37.8, 0.27, 1.38, 69, 1.10, 0.497, 0.2, 9.0, 6.7)],
                                dtype=self.dtypes)

        expected_dets_dict = {  'version'   : 'DETSV2.0',
                                'num_frames': 6,
                                'frames' : [
                                            ('elp1m008-fl05-20160225-0095-e90.fits', 2457444.656045),
                                            ('elp1m008-fl05-20160225-0096-e90.fits', 2457444.657980),
                                            ('elp1m008-fl05-20160225-0097-e90.fits', 2457444.659923),
                                            ('elp1m008-fl05-20160225-0098-e90.fits', 2457444.661883),
                                            ('elp1m008-fl05-20160225-0099-e90.fits', 2457444.663875),
                                            ('elp1m008-fl05-20160225-0100-e90.fits', 2457444.665812),
                                           ],
                                'num_detections' : 23,
                                'detections': [None] * 23
                             }

        dets = read_mtds_file(self.test_mtds_file)

        for key in expected_dets_dict.keys():
            if key == 'detections':
                self.assertEqual(len(expected_dets_dict[key]), len(dets[key]))
            else:
                self.assertEqual(expected_dets_dict[key], dets[key])

        det1 = dets['detections'][0]
        for frame in arange(expected_dets_dict['num_frames']):
            for column in expected_array.dtype.names:
                self.assertAlmostEqual(expected_array[column][frame], det1[column][frame], 7)


class TestUnpackTarball(TestCase):
    def setUp(self):
        self.dir_path = os.path.join(os.getcwd(), 'photometrics', 'tests')
        self.tar_path = os.path.join(self.dir_path, 'test_tar2.tar.gz')
        self.unpack_dir = os.path.join(self.dir_path, 'test_unpacked')
        # self.spectra_path = os.path.join(self.dir_path,'LCOEngineering_0001588447_ftn_20180714_58314.tar.gz')
        # self.spectra_unpack_dir = os.path.join(self.dir_path,'spectra_unpacked')

    def test_unpack(self):
        expected_file_name = os.path.join(self.unpack_dir, 'file1.txt')
        expected_num_files = 3
        files = unpack_tarball(self.tar_path, self.unpack_dir)

        self.assertEqual(expected_num_files, len(files))
        self.assertIn(expected_file_name, files)

    # def test_unpack_spectra(self):
    #     expected_file_name = os.path.join(self.spectra_unpack_dir,'ogg2m001-en06-20180713-0009-e00.fits')
    #     expected_num_files = 27
    #
    #     files = unpack_tarball(self.spectra_path,self.spectra_unpack_dir)
    #
    #     self.assertEqual(expected_num_files,len(files))
    #     self.assertEqual(expected_file_name,files[1])


class TestFrameAperturePhotometry(ExternalCodeUnitTest):

    def setUp(self):
        super(TestFrameAperturePhotometry, self).setUp()
        # needs to copy and rename the hotpants file
        self.test_hotpants_file = os.path.join(self.testfits_dir, 'hotpants_test_frame.fits')
        self.test_hotpants_file_COPIED = os.path.join(self.test_dir, 'coj2m0-hotpants-test-e93.fits')
        self.test_hotpants_file_COPIED = shutil.copy(os.path.abspath(self.test_hotpants_file), self.test_hotpants_file_COPIED)
        self.test_hotpants_file_rms = os.path.join(self.testfits_dir, 'hotpants_test_frame.rms.fits')
        self.test_hotpants_file_rms_COPIED = os.path.join(self.test_dir, 'coj2m0-hotpants-test-e93.rms.fits')
        self.test_hotpants_file_rms_COPIED = shutil.copy(os.path.abspath(self.test_hotpants_file_rms), self.test_hotpants_file_rms_COPIED)
        # The fixture predates L1ZPAPER; give it the zeropoint aperture proc-zeropoint would have written
        self.zp_aperture_pix = 4.0
        self.set_zeropoint_aperture(self.zp_aperture_pix)

        body_params = {
                                'id': 5555500,
                                'provisional_name': None,
                                'provisional_packed': None,
                                'name': '65803',
                                'origin': 'N',
                                'source_type': 'N',
                                'source_subtype_1': 'N3',
                                'source_subtype_2': 'PH',
                                'elements_type': 'MPC_MINOR_PLANET',
                                'active': False,
                                'fast_moving': False,
                                'urgency': None,
                                'epochofel': datetime(2021, 2, 25, 0, 0),
                                'orbit_rms': 0.56,
                                'orbinc': 3.40768,
                                'longascnode': 73.20234,
                                'argofperih': 319.32035,
                                'eccentricity': 0.3836409,
                                'meandist': 1.6444571,
                                'meananom': 77.75787,
                                'perihdist': None,
                                'epochofperih': None,
                                'abs_mag': 18.27,
                                'slope': 0.15,
                                'score': None,
                                'discovery_date': datetime(1996, 4, 11, 0, 0),
                                'num_obs': 829,
                                'arc_length': 7305.0,
                                'not_seen': 2087.29154187494,
                                'updated': True,
                                'ingest': datetime(2018, 8, 14, 17, 45, 42),
                                'update_time': datetime(2021, 3, 1, 19, 59, 56, 957500)
                                }

        self.test_body, created = Body.objects.get_or_create(**body_params)

        desig_params = { 'body' : self.test_body, 'value' : 'Didymos', 'desig_type' : 'N', 'preferred' : True, 'packed' : False}
        test_desig, created = Designations.objects.get_or_create(**desig_params)
        desig_params['value'] = '65803'
        desig_params['desig_type'] = '#'
        test_desig, created = Designations.objects.get_or_create(**desig_params)

        block_params = {
                        'body' : self.test_body,
                        'request_number' : '12345',
                        'block_start' : datetime(2024, 6, 10, 0, 40),
                        'block_end' : datetime(2024, 6, 10, 17, 59),
                        'obstype' : Block.OPT_IMAGING,
                        'num_observed' : 1
                        }
        self.test_block, created = Block.objects.get_or_create(**block_params)

        frame_params = {
                        'sitecode' : 'E10',
                        'instrument' : 'ep07',
                        'exptime' : 170.0,
                        'filter' : 'rp',
                        'block' : self.test_block,
                        'frametype' : Frame.NEOX_SUB_FRAMETYPE,
                        'zeropoint' : 27.0,
                        'zeropoint_err' : 0.03,
                        'fwhm' : 2.7,
                        'midpoint' : block_params['block_start'] + timedelta(minutes=5)
                    }
        
        frame_params['filename'] = f"{self.test_hotpants_file_COPIED[-29:]}"
        frame_params['midpoint'] = datetime(2024, 6, 10, 11, 30)
        frame_params['frameid'] = 12345
        self.test_e93_frame, created = Frame.objects.get_or_create(**frame_params)
        # Create NEOX_RED_FRAMETYPE type also
        red_frame_params = frame_params.copy()
        red_frame_params['frametype'] = Frame.NEOX_RED_FRAMETYPE
        red_frame_params['filename'] = red_frame_params['filename'].replace('e93', 'e92')
        frame, created = Frame.objects.get_or_create(**red_frame_params)
        # Create NEOX_SUB_FRAMETYPE type also
        sub_frame_params = frame_params.copy()
        sub_frame_params['frametype'] = Frame.BANZAI_RED_FRAMETYPE
        sub_frame_params['filename'] = red_frame_params['filename'].replace('e92', 'e91')
        frame, created = Frame.objects.get_or_create(**sub_frame_params)

        self.ephem_ra = 283.5721268
        self.ephem_dec = -25.0549843
        #self.ephem_ra = 262.9291150055555
        #self.ephem_dec = -28.491441521497585
        self.remove = True
        self.debug_print = False

    def test_rms_file_not_present(self):
        #Remove RMS file for this test
        os.remove(self.test_hotpants_file_rms_COPIED)
        expected_results = None
        results = single_frame_aperture_photometry(self.test_hotpants_file_COPIED, self.ephem_ra, self.ephem_dec, account_zps= True)
        self.assertEqual(expected_results, results)


    def compare_tables(self, expected_table, table, column, num_to_check, precision=6):
        for i in range(0, num_to_check+1):
            try:
                self.assertAlmostEqual(expected_table[column][i], table[column][i], precision)
            except TypeError:
                self.assertEqual(expected_table[column][i], table[column][i], precision)

    def set_zeropoint_aperture(self, radius_pix):
        """Write (or, with None, remove) the L1ZPAPER keyword in the copied e93 test frame"""
        with fits.open(self.test_hotpants_file_COPIED) as hdulist:
            if radius_pix is None:
                del hdulist[0].header['L1ZPAPER']
            else:
                hdulist[0].header['L1ZPAPER'] = (radius_pix, 'Radius of zeropoint aperture [pixels]')
            hdulist.writeto(self.test_hotpants_file_COPIED, overwrite=True, checksum=True)

    def pixel_scale(self):
        header, cattype = get_header(self.test_hotpants_file_COPIED)
        return proj_plane_pixel_scales(header['wcs']).mean() * 3600.0

    def expected_photometry(self, radius_pix, account_zps, zp_aperture_pix):
        """Independent computation of what single_frame_aperture_photometry should return for an
        aperture of <radius_pix> PIXELS: a pixel-coordinate CircularAperture at the ephemeris position"""
        header, cattype = get_header(self.test_hotpants_file_COPIED)
        wcs = header['wcs']
        pixel_scale = proj_plane_pixel_scales(wcs).mean() * 3600.0
        position = SkyCoord(self.ephem_ra * u.deg, self.ephem_dec * u.deg, frame='icrs')
        x, y = position.to_pixel(wcs)
        data = fits.getdata(self.test_hotpants_file_COPIED) / header['exptime']
        rms = fits.getdata(self.test_hotpants_file_rms_COPIED) / header['exptime']
        phot = aperture_photometry(data, CircularAperture((x, y), r=radius_pix), error=rms)

        FLUX2MAG = 2.5/np.log(10)
        expected = QTable()
        expected['id'] = [1]
        expected['xcenter'] = [x] * u.pix
        expected['ycenter'] = [y] * u.pix
        expected['sky_center'] = [position]
        expected['aperture_sum'] = phot['aperture_sum']
        expected['aperture_sum_err'] = phot['aperture_sum_err']
        expected['FWHM'] = self.test_e93_frame.fwhm
        expected['ZP'] = self.test_e93_frame.zeropoint
        expected['ZP_sig'] = self.test_e93_frame.zeropoint_err
        expected['mag'] = -2.5*np.log10(expected['aperture_sum'])
        if account_zps:
            expected['mag'] += self.test_e93_frame.zeropoint
        expected['magerr'] = FLUX2MAG * expected['aperture_sum_err'] / expected['aperture_sum']
        expected['SNR'] = expected['aperture_sum'] / expected['aperture_sum_err']
        expected['filter'] = self.test_e93_frame.filter
        expected['aperture_radius_pix'] = [radius_pix]
        expected['aperture_radius_arcsec'] = [radius_pix * pixel_scale]
        expected['pixel_scale'] = [pixel_scale]
        expected['zeropoint_aperture_pix'] = [zp_aperture_pix]
        return expected

    def check_photometry(self, aperture_radius_pix, account_zps, zp_aperture_pix=None):
        if zp_aperture_pix is None:
            zp_aperture_pix = self.zp_aperture_pix
        radius_pix = aperture_radius_pix
        if radius_pix is None:
            radius_pix = zp_aperture_pix
        expected = self.expected_photometry(radius_pix, account_zps, zp_aperture_pix)

        results = single_frame_aperture_photometry(self.test_hotpants_file_COPIED, self.ephem_ra, self.ephem_dec, account_zps=account_zps, aperture_radius_pix=aperture_radius_pix, background_subtract=False)

        self.assertEqual(expected.dtype, results.dtype)
        self.assertEqual(expected.colnames, results.colnames)
        self.assertEqual(len(expected), len(results))
        for column in expected.colnames:
            self.compare_tables(expected, results, column=column, num_to_check=0)
        return results

    def test_single_frame_aperture_photometry_default_settings(self):
        results = self.check_photometry(aperture_radius_pix=None, account_zps=True)

        # The default is the frame's zeropoint aperture, so target and zeropoint are on the same scale
        self.assertEqual(self.zp_aperture_pix, results['aperture_radius_pix'][0])
        self.assertEqual(self.zp_aperture_pix, results['zeropoint_aperture_pix'][0])
        self.assertAlmostEqual(self.zp_aperture_pix * self.pixel_scale(), results['aperture_radius_arcsec'][0], 6)

    def test_single_frame_aperture_photometry_default_without_zeropoint_aperture_raises(self):
        self.set_zeropoint_aperture(None)

        with self.assertRaisesRegex(NeoException, 'no zeropoint aperture'):
            single_frame_aperture_photometry(self.test_hotpants_file_COPIED, self.ephem_ra, self.ephem_dec, account_zps=True)

    def test_single_frame_aperture_photometry_manual_ap_without_zeropoint_aperture(self):
        self.set_zeropoint_aperture(None)

        results = self.check_photometry(aperture_radius_pix=3.375, account_zps=True, zp_aperture_pix=-99.0)

        self.assertEqual(3.375, results['aperture_radius_pix'][0])
        self.assertEqual(-99.0, results['zeropoint_aperture_pix'][0])

    def test_single_frame_aperture_photometry_default_ap_ignore_zps(self):
        self.check_photometry(aperture_radius_pix=None, account_zps=False)

    def test_single_frame_aperture_photometry_manual_ap_include_zps(self):
        radius_pix = 3.375
        results = self.check_photometry(aperture_radius_pix=radius_pix, account_zps=True)

        self.assertEqual(radius_pix, results['aperture_radius_pix'][0])
        # The zeropoint aperture is recorded even when a different radius is used, so the mismatch is visible
        self.assertEqual(self.zp_aperture_pix, results['zeropoint_aperture_pix'][0])
        # The same radius as a sky aperture (radius in arcsec through the WCS) must give nearly the same flux: pixels
        # are pixels. Not exactly the same: photutils converts a sky radius with the pixel scale at the position, the
        # recorded arcsec radius uses the mean over the frame, and this WCS's scales differ by a few tenths of a percent
        header, cattype = get_header(self.test_hotpants_file_COPIED)
        position = SkyCoord(self.ephem_ra * u.deg, self.ephem_dec * u.deg, frame='icrs')
        sky_aperture = SkyCircularAperture(position, r=results['aperture_radius_arcsec'][0] * u.arcsec)
        sky_sum = aperture_photometry(fits.getdata(self.test_hotpants_file_COPIED) / header['exptime'], sky_aperture, wcs=header['wcs'])['aperture_sum'][0]
        self.assertAlmostEqual(1.0, results['aperture_sum'][0] / sky_sum, delta=0.01)
        # ...and not what the old arcsec reading of 3.375 (~12.5 px) gave
        self.assertLess(results['aperture_sum'][0], 104.84)

    def test_single_frame_aperture_photometry_manual_ap_ignore_zps(self):
        self.check_photometry(aperture_radius_pix=3.375, account_zps=False)

class TestDetermineAstcropOptions(SimpleTestCase):
    def setUp(self):
        self.test_dir = '/tmp/foo' #Doesn't need to be actually valid/existing as only needed for string compares
        self.test_file = 'tfn1m014-fa20-20221104-0207-e91-chisel.fits'

    def test_fullsize(self):
        expected_cmdline = f'--mode=img --section=1:1991,1:511 --hdu=<hdu> --append --metaname=<hdu> --output={self.test_dir}{os.sep}tfn1m014-fa20-20221104-0207-e91-chisel-trim.fits tfn1m014-fa20-20221104-0207-e91-chisel.fits'

        output_filename, cmdline = determine_astcrop_options(self.test_file, self.test_dir, 0, 1991, 0, 511)

        self.assertEqual(expected_cmdline, cmdline)

    def test_crop(self):
        expected_cmdline = f'--mode=img --section=42:1949,42:469 --hdu=<hdu> --append --metaname=<hdu> --output={self.test_dir}{os.sep}tfn1m014-fa20-20221104-0207-e91-chisel-trim.fits tfn1m014-fa20-20221104-0207-e91-chisel.fits'

        output_filename, cmdline = determine_astcrop_options(self.test_file, self.test_dir, 42, 1991-42, 42, 511-42)

        self.assertEqual(expected_cmdline, cmdline)

    def test_negative(self):
        expected_cmdline = f'--mode=img --section=1:1991,1:511 --hdu=<hdu> --append --metaname=<hdu> --output={self.test_dir}{os.sep}tfn1m014-fa20-20221104-0207-e91-chisel-trim.fits tfn1m014-fa20-20221104-0207-e91-chisel.fits'

        output_filename, cmdline = determine_astcrop_options(self.test_file, self.test_dir, -1, 1991, -42, 511)

        self.assertEqual(expected_cmdline, cmdline)


class TestDetermineAstwarpOptions(SimpleTestCase):
    def setUp(self):
        self.test_dir = '/tmp/foo' #Doesn't need to be actually valid/existing as only needed for string compares

    def test_1(self):
        expected_cmdline = f'-hINPUT-NO-SKY --center=119.2346118,8.39523331 --widthinpix --width=1991.0,511.0 --output={self.test_dir}/tfn1m014-fa20-20221104-0207-e91-crop.fits tfn1m014-fa20-20221104-0207-e91-chisel.fits'

        output_filename, cmdline = determine_astwarp_options('tfn1m014-fa20-20221104-0207-e91-chisel.fits', self.test_dir, 119.2346118, 8.39523331)

        self.assertEqual(expected_cmdline, cmdline)

    def test_change_center(self):
        expected_cmdline = f'-hINPUT-NO-SKY --center=120,9 --widthinpix --width=1991.0,511.0 --output={self.test_dir}/tfn1m014-fa20-20221104-0213-e91-crop.fits tfn1m014-fa20-20221104-0213-e91-chisel.fits'

        output_filename, cmdline = determine_astwarp_options('tfn1m014-fa20-20221104-0213-e91-chisel.fits', self.test_dir, 120, 9)

        self.assertEqual(expected_cmdline, cmdline)

    def test_skycoord_center(self):
        expected_cmdline = f'-hINPUT-NO-SKY --center=119.2346118,8.39523331 --widthinpix --width=1991.0,511.0 --output={self.test_dir}/tfn1m014-fa20-20221104-0207-e91-crop.fits tfn1m014-fa20-20221104-0207-e91-chisel.fits'

        center = SkyCoord(119.2346118, 8.39523331, unit = 'deg')

        output_filename, cmdline = determine_astwarp_options('tfn1m014-fa20-20221104-0207-e91-chisel.fits', self.test_dir, center.ra.value, center.dec.value)

        self.assertEqual(expected_cmdline, cmdline)

    def test_change_dims(self):
        expected_cmdline = f'-hINPUT-NO-SKY --center=119.2346118,8.39523331 --widthinpix --width=2000,550 --output={self.test_dir}/tfn1m014-fa20-20221104-0207-e91-crop.fits tfn1m014-fa20-20221104-0207-e91-chisel.fits'

        center = SkyCoord(119.2346118, 8.39523331, unit = 'deg')

        output_filename, cmdline = determine_astwarp_options('tfn1m014-fa20-20221104-0207-e91-chisel.fits', self.test_dir, center.ra.value, center.dec.value, 2000, 550)

        self.assertEqual(expected_cmdline, cmdline)

    def test_samename(self):
        expected_cmdline = f'-hINPUT-NO-SKY --center=119.2346118,8.39523331 --widthinpix --width=2000,550 --output={self.test_dir}/banzai_test_frame-crop.fits banzai_test_frame-chisel.fits'

        center = SkyCoord(119.2346118, 8.39523331, unit = 'deg')

        output_filename, cmdline = determine_astwarp_options('banzai_test_frame-chisel.fits', self.test_dir, center.ra.value, center.dec.value, 2000, 550)

        self.assertEqual(expected_cmdline, cmdline)


class TestDetermineAstarithmeticOptions(SimpleTestCase):
    def setUp(self):
        self.test_dir = '/tmp/foo'
        self.test_files = ['tfn1m014-fa20-20221104-0207-e91-crop.fits',
                           'tfn1m014-fa20-20221104-0208-e91-crop.fits',
                           'tfn1m014-fa20-20221104-0209-e91-crop.fits',
                           'tfn1m014-fa20-20221104-0210-e91-crop.fits',
                           'tfn1m014-fa20-20221104-0211-e91-crop.fits',
                           'tfn1m014-fa20-20221104-0212-e91-crop.fits',
                           'tfn1m014-fa20-20221104-0213-e91-crop.fits']
        self.filenames_list = " ".join(self.test_files)
        self.first3_filenames_list = " ".join(self.test_files[:3])
        self.last3_filenames_list = " ".join(self.test_files[-3:])
        self.test_stack_files = [f.replace('-crop', '-combine-superstack') for f in self.test_files]
        self.stack_filenames_list = " ".join(self.test_stack_files)

        self.maxDiff = None

    def test_7files(self):
        expected_cmdline = f'--globalhdu ALIGNED --output={self.test_dir}/{self.test_files[0].replace("-crop", "-combine")} {self.filenames_list} 7 2 0.05 sigclip-mean'

        output_filename, cmdline = determine_astarithmetic_options(self.test_files, self.test_dir)

        self.assertEqual(expected_cmdline, cmdline)

    def test_3files(self):
        expected_cmdline = f'--globalhdu ALIGNED --output={self.test_dir}/{self.test_files[0].replace("-crop", "-combine")} {self.first3_filenames_list} 3 2 0.05 sigclip-mean'

        output_filename, cmdline = determine_astarithmetic_options(self.test_files[:3], self.test_dir)

        self.assertEqual(expected_cmdline, cmdline)

    def test_last3files(self):
        expected_cmdline = f'--globalhdu ALIGNED --output={self.test_dir}/{self.test_files[-3].replace("-crop", "-combine")} {self.last3_filenames_list} 3 2 0.05 sigclip-mean'

        output_filename, cmdline = determine_astarithmetic_options(self.test_files[-3:], self.test_dir)

        self.assertEqual(expected_cmdline, cmdline)

    def test_hdu(self):
        expected_cmdline = f'--globalhdu 1 --output={self.test_dir}/{self.test_files[0].replace("-crop", "-combine")} {self.filenames_list} 7 2 0.05 sigclip-mean'

        output_filename, cmdline = determine_astarithmetic_options(self.test_files, self.test_dir, hdu=1)

        self.assertEqual(expected_cmdline, cmdline)

    def test_stacks(self):
        midpoint_index = int(len(self.test_stack_files) / 2)
        output_file = os.path.join(self.test_dir, self.test_files[midpoint_index].replace("-crop", "-combine-hyperstack").replace("-0210", ""))
        expected_cmdline = f'--globalhdu ALIGNED --output={output_file} {self.stack_filenames_list} 7 2 0.05 sigclip-mean'

        output_filename, cmdline = determine_astarithmetic_options(self.test_stack_files, self.test_dir)

        self.assertEqual(expected_cmdline, cmdline)


class TestDetermineImageStats(ExternalCodeUnitTest):
    def setUp(self):
        super(TestDetermineImageStats, self).setUp()

        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')
        self.precision = 4

    def test_1(self):
        expected_mean = 404.2137
        expected_std = 35.0392

        mean, std = determine_image_stats(self.test_banzai_file_COPIED)

        self.assertEqual(expected_mean, mean)
        self.assertEqual(expected_std, std)

    def test_null_filename(self):
        filename = None
        expected_mean = None
        expected_std = None

        mean, std = determine_image_stats(filename)

        self.assertEqual(expected_mean, mean)
        self.assertEqual(expected_std, std)

    def test_box_no_defaults(self):
        '''This can be replicated in AstroPy but the order of axes, origin and
        range specifications are all different...
        from astropy.io import fits
        from astropy.stats import sigma_clipped_stats
        data = fits.getdata('photometrics/tests/banzai_test_frame.fits', ext=0)
        sigma_clipped_stats(data[1366-1:1375-1,596-1:605-1], sigma=3)
        (397.37677, 398.81302, 33.955204)
        # mean      median      std dev
        '''

        expected_mean = 397.37677
        expected_std = 33.9552

        mean, std = determine_image_stats(self.test_banzai_file_COPIED, center=(600, 1370), size=(9,9) )

        self.assertAlmostEqual(expected_mean, mean, self.precision)
        self.assertAlmostEqual(expected_std, std, self.precision)

    def test_box2_no_defaults(self):
        expected_mean = 405.45273
        expected_std = 33.431175

        mean, std = determine_image_stats(self.test_banzai_file_COPIED, center=(11, 11), size=(21,21) )

        self.assertAlmostEqual(expected_mean, mean, self.precision)
        self.assertAlmostEqual(expected_std, std, self.precision)

class TestDetermineImageStatsFromFits(ExternalCodeUnitTest):
    def setUp(self):
        super(TestDetermineImageStatsFromFits, self).setUp()

        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')
        self.precision = 4

    def test_1(self):
        expected_mean = sigma_clipped_stats(fits.getdata(self.test_banzai_file_COPIED), sigma = 3, maxiters = 5)[0]
        expected_std = sigma_clipped_stats(fits.getdata(self.test_banzai_file_COPIED), sigma = 3, maxiters = 5)[2]

        mean, std = determine_image_stats_from_fits(self.test_banzai_file_COPIED)

        self.assertEqual(expected_mean, mean)
        self.assertEqual(expected_std, std)

    def test_null_filename(self):
        filename = None
        expected_mean = None
        expected_std = None

        mean, std = determine_image_stats_from_fits(filename)

        self.assertEqual(expected_mean, mean)
        self.assertEqual(expected_std, std)

    def test_box_no_defaults(self):
        '''This can be replicated in AstroPy but the order of axes, origin and
        range specifications are all different...
        from astopy.io import fits
        from astropy.stats import sigma_clipped_stats
        data = fits.getdata('photometrics/tests/banzai_test_frame.fits', ext=0)
        sigma_clipped_stats(data[1366-1:1375-1,596-1:605-1], sigma=3)
        (397.37677, 398.81302, 33.955204)
        # mean      median      std dev
        '''

        expected_mean = 397.37677
        expected_std = 33.9552

        mean, std = determine_image_stats_from_fits(self.test_banzai_file_COPIED, center=(600, 1370), size=(9,9) )

        self.assertAlmostEqual(expected_mean, mean, self.precision)
        self.assertAlmostEqual(expected_std, std, self.precision)

    def test_box2_no_defaults(self):
        expected_mean = 405.45273
        expected_std = 33.431175

        mean, std = determine_image_stats_from_fits(self.test_banzai_file_COPIED, center=(11, 11), size=(21,21) )

        self.assertAlmostEqual(expected_mean, mean, self.precision)
        self.assertAlmostEqual(expected_std, std, self.precision)

class TestDetermineStatsinBoxes(ExternalCodeUnitTest):
    def setUp(self):

        super(TestDetermineStatsinBoxes, self).setUp()
        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')
        self.filename = self.test_banzai_file_COPIED
        self.precision = 4

    def test_determine_stats_in_boxes(self):

        filebasename = os.path.basename(self.filename)
        frame = Frame.objects.filter(filename = filebasename)
        determined_stats = determine_stats_in_boxes(frame, self.filename)
        self.assertEqual(len(determined_stats), 4)
        for i in range(0, len(determined_stats)):
            self.assertEqual(type(determined_stats[i]), type([]))
            self.assertEqual(len(determined_stats[i]), 3)
            for j in range(0, len(determined_stats[i])):
                self.assertEqual(type(determined_stats[i][j]), type([]))
                self.assertEqual(len(determined_stats[i][j]), 3)
        expected_tuple = ([[396.0893859863281, 395.49700927734375, 395.6500549316406],
                        [399.9060363769531, 416.3839416503906, 412.6002502441406],
                        [429.7848205566406, 410.1677551269531, 406.4407043457031]],
                        [[33.26267623901367, 31.74565315246582, 28.088960647583008],
                        [31.029478073120117, 33.14799118041992, 39.418983459472656],
                        [31.536035537719727, 36.009647369384766, 38.264678955078125]],
                        [[338, 1014, 1690], [338, 1014, 1690], [338, 1014, 1690]],
                        [[1697, 1697, 1697], [1018, 1018, 1018], [339, 339, 339]])

        self.assertEqual(determined_stats, expected_tuple)

    def test_badness_good_file(self):
        bad_subtraction = determine_bad_subtractions_in_box_stats(None, fits_filepath = self.filename, badness_threshold= 1000)
        self.assertEqual(bad_subtraction, None)

    def test_badness_bad_file(self):
        bad_subtraction = determine_bad_subtractions_in_box_stats(None, fits_filepath = self.filename, badness_threshold= 1)
        print(bad_subtraction)
        self.assertEqual(bad_subtraction, os.path.basename(self.filename))

    def test_format_box_stats_for_pretty_print(self):
        expected_lists = ([["396.089 +- 33.263", "395.497 +- 31.746", "395.650 +- 28.089"],
                           ["399.906 +- 31.029", "416.384 +- 33.148", "412.600 +- 39.419"],
                           ["429.785 +- 31.536", "410.168 +- 36.010", "406.441 +- 38.265"]],
                          [["(338, 1697)", "(1014, 1697)", "(1690, 1697)"],
                           ["(338, 1018)", "(1014, 1018)", "(1690, 1018)"],
                           ["(338, 339)", "(1014, 339)", "(1690, 339)"]])
        pretty_printed_lists = format_box_stats_for_pretty_print(None, self.filename)
        self.assertEqual(len(expected_lists), len(pretty_printed_lists))
        self.assertEqual(len(expected_lists[0]), len(pretty_printed_lists[0]))
        for i in range (0, len(expected_lists[0]) - 1):
            for j in range(0, len(expected_lists[0][i]) - 1):
                self.assertEqual(len(expected_lists[i][j]), len(pretty_printed_lists[i][j]))
        self.assertEqual(expected_lists, pretty_printed_lists)

class TestDetermineAstconverttOptions(SimpleTestCase):
    def setUp(self):
        self.test_dir = '/tmp/foo'
        self.test_file = 'tfn1m014-fa20-20221104-0213-e91.fits'

    def test_1(self):
        mean = 2207.726
        std = 50.70005
        low = mean - 0.5 * std
        high = mean + 25 * std

        expected_cmdline = f'{self.test_file} -L {low} -H {high} -hSCI --colormap=sls-inverse --output={self.test_dir}/{self.test_file.replace(".fits", ".pdf")}'

        output_filename, cmdline = determine_astconvertt_options(self.test_file, self.test_dir, mean, std)

        self.assertEqual(expected_cmdline, cmdline)

    def test_change_inputs(self):
        mean = 3000
        std = 25
        low = mean - 0.5 * std
        high = mean + 25 * std

        expected_cmdline = f'{self.test_file} -L {low} -H {high} -hSCI --colormap=sls-inverse --output={self.test_dir}/{self.test_file.replace(".fits", ".pdf")}'

        output_filename, cmdline = determine_astconvertt_options(self.test_file, self.test_dir, mean, std)

        self.assertEqual(expected_cmdline, cmdline)

    def test_change_hdu(self):
        mean = 2207.726
        std = 50.70005
        low = mean - 0.5 * std
        high = mean + 25 * std

        expected_cmdline = f'{self.test_file} -L {low} -H {high} -hALIGNED --colormap=sls-inverse --output={self.test_dir}/{self.test_file.replace(".fits", ".pdf")}'

        output_filename, cmdline = determine_astconvertt_options(self.test_file, self.test_dir, mean, std, hdu='ALIGNED')

        self.assertEqual(expected_cmdline, cmdline)

@skipIf(True, "Needs run_astnoisechisel porting over")
class TestRunAstcrop(ExternalCodeUnitTest):
    def setUp(self):
        super(TestRunAstcrop, self).setUp()

        # needs to modify the original image when running astwarp
        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')

        self.test_file, status = run_astnoisechisel(test_banzai_file_COPIED, self.test_dir, bkgd_only=True)

        self.output_filename = os.path.join(self.test_dir, self.test_file.replace('-chisel', '-chisel-trim'))

        self.center_RA = 272.953000468
        self.center_DEC = 1.28040205532

        # Disable anything below CRITICAL level
        logging.disable(logging.CRITICAL)

        self.remove = True
        self.maxDiff = None

    def return_fits_dims(self, filename, keywords = ['NAXIS1', 'NAXIS2']):
        dims = {}
        with fits.open(filename) as hdulist:
            for hdu in hdulist:
                header = hdu.header
                dims[hdu.name] = []
                for key in keywords:
                    dims[hdu.name].append(header.get(key, None))
        return dims

    def touch(self, fname, times=None):
        with open(fname, 'a'):
            os.utime(fname, times)

    def test_nofilename(self):
        expected_filename = None
        expected_status = -2

        cropped_filename, status = run_astcrop(None, self.test_dir, 0, 1991, 0, 511)

        self.assertEqual(expected_filename, cropped_filename)
        self.assertEqual(expected_status, status)

    def test_nonexistant_filename(self):
        expected_filename = None
        expected_status = -1

        cropped_filename, status = run_astcrop('/foo/bar', self.test_dir, 0, 1991, 0, 511)

        self.assertEqual(expected_filename, cropped_filename)
        self.assertEqual(expected_status, status)

    def test_zerobased(self):
        expected_status = 0
        expected_naxis1 = 1991.0
        expected_naxis2 = 511.0
        expected_vals = [expected_naxis1, expected_naxis2, self.center_RA, self.center_DEC]

        hdr_keywords = ['NAXIS1', 'NAXIS2', 'CRVAL1', 'CRVAL2']
        cropped_filename, status = run_astcrop(self.test_file, self.test_dir, 0, 1991, 0, 511)
        all_dims = self.return_fits_dims(self.output_filename, keywords= hdr_keywords)

        self.assertEquals(expected_status, status)
        self.assertTrue(os.path.exists(self.output_filename))
        self.assertEquals(self.output_filename, cropped_filename)
        for hduname, dims in all_dims.items():
            for i, keyword in enumerate(hdr_keywords):
                if dims[i] is not None:
                    self.assertEquals(expected_vals[i], dims[i], msg=f"Failure in {hduname} on {keyword}")

    def test_change_center(self):
        expected_status = 0
        expected_naxis1 = 1981
        expected_naxis2 = 492
        expected_vals = [expected_naxis1, expected_naxis2, self.center_RA, self.center_DEC]

        hdr_keywords = ['NAXIS1', 'NAXIS2', 'CRVAL1', 'CRVAL2']
        cropped_filename, status = run_astcrop(self.test_file, self.test_dir, 10, 1990, 10, 501)
        all_dims = self.return_fits_dims(self.output_filename, keywords = hdr_keywords)

        self.assertEquals(expected_status, status)
        self.assertTrue(os.path.exists(self.output_filename))
        self.assertEquals(self.output_filename, cropped_filename)
        for hduname, dims in all_dims.items():
            for i, keyword in enumerate(hdr_keywords):
                if dims[i] is not None:
                    self.assertEquals(expected_vals[i], dims[i], msg=f"Failure in {hduname} on {keyword}")


class TestRunAstarithmetic(ExternalCodeUnitTest):
    def setUp(self):
        super(TestRunAstarithmetic, self).setUp()

        self.center_RA = 272.9615245
        self.center_DEC = 1.2784917

        # needs to modify the original image when running astarithmetic
        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')

        self.test_filenames = []
        for frame_num in range(200,205):
            new_filename = f'tfn1m042-fa42-20230707-{frame_num:04d}-e91.fits'
            new_filename = os.path.join(self.test_dir, new_filename)
            shutil.copy(self.test_banzai_file_COPIED, new_filename)
            run_astwarp(new_filename, self.test_dir, self.center_RA, self.center_DEC)
            self.test_filenames.append(new_filename.replace('.fits', '-crop.fits'))

        self.output_filename = os.path.join(self.test_dir, self.test_filenames[0].replace('-crop', '-combine'))

        # Disable anything below CRITICAL level
        logging.disable(logging.CRITICAL)

        self.remove = True
        self.maxDiff = None

    def touch(self, fname, times=None):
        with open(fname, 'a'):
            os.utime(fname, times)

    def test_1(self):
        expected_status = 0

        combined_filename, status = run_astarithmetic(self.test_filenames, self.test_dir)

        self.assertEquals(expected_status, status)
        self.assertTrue(os.path.exists(self.output_filename))
        self.assertEquals(self.output_filename, combined_filename)

    def test_nonexistent_filenames(self):
        expected_status = -1
        expected_filename = None
        filenames = ['filename1.foo', 'filename2.foo', 'filename3.foo']

        combined_filename, status = run_astarithmetic(filenames, self.test_dir)

        self.assertEquals(expected_status, status)
        self.assertEquals(expected_filename, combined_filename)

    def test_existing_output_filename(self):
        expected_status = 1
        self.touch(self.output_filename)

        combined_filename, status = run_astarithmetic(self.test_filenames, self.test_dir)

        self.assertEquals(expected_status, status)
        self.assertTrue(os.path.exists(self.output_filename))


class TestRunAststatistics(ExternalCodeUnitTest):
    def setUp(self):
        super(TestRunAststatistics, self).setUp()

        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')

        # Disable anything below CRITICAL level
        logging.disable(logging.CRITICAL)

        self.remove = True
        self.maxDiff = None

    def test_cmdline(self):
        expected_cmdline_mean = f'aststatistics {self.test_banzai_file_COPIED} -hSCI --sigclip-mean --sclipparams=3,5'
        expected_cmdline_std = f'aststatistics {self.test_banzai_file_COPIED} -hSCI --sigclip-std --sclipparams=3,5'

        mean, cmdline_mean = run_aststatistics(self.test_banzai_file_COPIED, 'mean', dbg=True)
        std, cmdline_std = run_aststatistics(self.test_banzai_file_COPIED, 'std', dbg=True)

        self.assertEquals(expected_cmdline_mean, cmdline_mean)
        self.assertEquals(expected_cmdline_std, cmdline_std)

    def test_change_hdu(self):
        expected_cmdline_mean = f'aststatistics {self.test_banzai_file_COPIED} -hALIGNED --sigclip-mean --sclipparams=3,5'
        expected_cmdline_std = f'aststatistics {self.test_banzai_file_COPIED} -hALIGNED --sigclip-std --sclipparams=3,5'

        mean, cmdline_mean = run_aststatistics(self.test_banzai_file_COPIED, 'mean', hdu='ALIGNED', dbg=True)
        std, cmdline_std = run_aststatistics(self.test_banzai_file_COPIED, 'std', hdu='ALIGNED', dbg=True)

        self.assertEquals(expected_cmdline_mean, cmdline_mean)
        self.assertEquals(expected_cmdline_std, cmdline_std)

    def test_outputs(self):
        expected_mean = b'4.042137e+02\n'
        expected_std = b'3.503920e+01\n'
        expected_status = 0

        mean, status_m = run_aststatistics(self.test_banzai_file_COPIED, 'mean')
        std, status_s = run_aststatistics(self.test_banzai_file_COPIED, 'std')

        self.assertEquals(expected_mean, mean)
        self.assertEquals(expected_std, std)
        self.assertEquals(expected_status, status_m)
        self.assertEquals(expected_status, status_s)

class TestRunAstconvertt(ExternalCodeUnitTest):
    def setUp(self):
        super(TestRunAstconvertt, self).setUp()

        # needs to modify the original image when running astconvertt
        shutil.copy(os.path.abspath(self.test_banzai_file), self.test_dir)
        self.test_banzai_file_COPIED = os.path.join(self.test_dir, 'banzai_test_frame.fits')

        self.output_filename = os.path.join(self.test_dir, self.test_banzai_file_COPIED.replace('.fits', '.pdf'))

        self.mean = 405.2504
        self.std = 36.74769

        # Disable anything below CRITICAL level
        logging.disable(logging.CRITICAL)

        self.remove = True
        self.maxDiff = None

    def touch(self, fname, times=None):
        with open(fname, 'a'):
            os.utime(fname, times)

    def test_1(self):
        expected_status = 0

        pdf_filename, status = run_astconvertt(self.test_banzai_file_COPIED, self.test_dir, self.mean, self.std)

        self.assertEquals(expected_status, status)
        self.assertTrue(os.path.exists(self.output_filename))
        self.assertEquals(pdf_filename, self.output_filename)

    def test_existing_output_filename(self):
        expected_status = 1
        self.touch(self.output_filename)

        pdf_filename, status = run_astconvertt(self.test_banzai_file_COPIED, self.test_dir, self.mean, self.std)

        self.assertEquals(expected_status, status)
        self.assertTrue(os.path.exists(self.output_filename))


class TestGetCatalogApertures(ExternalCodeUnitTest):
    """A multi-aperture catalog only records its first four apertures (SEXAPED1-4); the full set,
    and which one the zeropoint is fitted to, come from the SExtractor config that
    setup_sextractor_dir() left beside the catalog"""

    def setUp(self):
        super().setUp()
        self.catfile = os.path.join(self.test_dir, 'tfn1m014-fa20-20231121-0043-e92_ldac.fits')
        shutil.copy(os.path.join('photometrics', 'tests', 'banzai_test_multiaper_ldac.fits'), self.catfile)
        self.config_file = os.path.join(self.test_dir, 'sextractor_neox_ldac_multiaper.conf')
        shutil.copy(os.path.join(self.source_dir, 'sextractor_neox_ldac_multiaper.conf'), self.config_file)
        self.header, self.table = extract_catalog(self.catfile, 'BANZAI_LDAC', flag_filter=7)

    def rewrite_apertures(self, apertures, zp_aperture):
        with open(self.config_file) as fh:
            lines = fh.readlines()
        with open(self.config_file, 'w') as fh:
            for line in lines:
                if line.startswith('PHOT_APERTURES'):
                    line = f'PHOT_APERTURES {apertures}\n'
                elif line.startswith('#NEOX_ZP_APERTURE'):
                    line = f'#NEOX_ZP_APERTURE {zp_aperture}\n'
                fh.write(line)

    def test_apertures_from_the_config(self):
        diameters, zp_index = get_catalog_apertures(self.catfile, self.header, self.table)

        assert_allclose([5.13, 10.27, 15.40, 20.53, 22.00, 25.67, 30.80, 35.93, 41.06, 46.20, 51.33], diameters)
        self.assertEqual(4, zp_index)

    def test_no_config_beside_the_catalog(self):
        os.remove(self.config_file)

        with self.assertRaisesRegex(NeoException, 'no sextractor_neox_ldac_multiaper.conf beside it'):
            get_catalog_apertures(self.catfile, self.header, self.table)

    def test_config_is_not_the_one_the_catalog_was_extracted_with(self):
        # eleven apertures of the ef02 1"..20" ladder: the right number, but not the recorded SEXAPED1-4
        self.rewrite_apertures('2.93,5.87,8.80,11.74,14.67,17.60,20.54,23.47,26.41,29.34,32.28', 14.67)

        with self.assertRaisesRegex(NeoException, 'do not match the apertures recorded'):
            get_catalog_apertures(self.catfile, self.header, self.table)

    def test_config_has_a_different_number_of_apertures(self):
        self.rewrite_apertures('5.13,10.27,15.40,20.53', 20.53)

        with self.assertRaisesRegex(NeoException, 'has 4 PHOT_APERTURES but .* has 11 apertures'):
            get_catalog_apertures(self.catfile, self.header, self.table)
