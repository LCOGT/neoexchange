import logging
import time
import os
from sys import argv
from datetime import datetime, timedelta
import warnings

from django.conf import settings
from django.core.files import File
from django.core.files.storage import default_storage
from dramatiq import pipeline
from dramatiq.middleware.time_limit import TimeLimitExceeded
import calviacat as cvc
from astropy.wcs import FITSFixedWarning
import astropy.coordinates as coord

from core.models import Frame
from core.models.async_process import AsyncError
from core.models.pipelines import PipelineProcess, PipelineOutput
from core.utils import save_to_default, NeoException
from core.views import find_matching_image_file, run_sextractor_make_catalog, \
    run_scamp, find_block_for_frame, make_new_catalog_entry
from core.tasks import send_task, run_pipeline
from photometrics.catalog_subs import FITSHdrException, open_fits_catalog, \
    get_catalog_header, increment_red_level, get_reference_catalog, extract_catalog, \
    existing_catalog_coverage, reset_database_connection, get_header, \
    update_zeropoint, update_frame_zeropoint, get_or_create_CatalogSources, \
    create_initial_MRO_wcs, GAIA_CATALOG_EPOCHS
from photometrics.photometry_subs import map_filter_to_calfilter
from photometrics.external_codes import updateFITSWCS, updateFITScalib, get_catalog_apertures

logger = logging.getLogger(__name__)

# Reference RMS (arcsec) above which a "good" astrometric fit is suspicious for
# 1m0/2m0 data against Gaia (a healthy fit gives ~0.03"); the classic cause is a
# reference catalog not at the epoch of observation
MAX_GOOD_ASTROMETRIC_RMS = 0.1

class PrepareFramePipeline(PipelineProcess):
    """
    Performs frame preparation for a FITS image.
    (This is currently a no-op for everything other than MRO data (which
    needs an initial WCS creating)
    """
    short_name = 'prepare'
    long_name = 'Prepare images for pipeline processing'
    inputs = {
        'fits_file': {
            'default': None,
            'long_name': 'Filepath to image file to process'
        },
        'origin' : {
            'default': 'LCO',
            'long_name': "Origin of the data (only origin='MRO' triggers processing)"
        }
    }
    class Meta:
        proxy = True

    def do_pipeline(self, tmpdir, **inputs):
        fits_filepath = inputs.get('fits_file')
        origin = inputs.get('origin')
        try:
            if origin == 'MRO' and fits_filepath:
                status = create_initial_MRO_wcs(fits_filepath)

                if status < 0:
                    msg = f"Error creating initial WCS for fits frame {fits_filepath}"
                    logger.error(msg)
                    self.log(msg)
                    raise NeoException(msg)

        except NeoException as ex:
            logger.error('Error with frame preparation: {}'.format(ex))
            self.log('Error with frame preparation: {}'.format(ex))
            raise AsyncError('Error performing frame preparation')
        except TimeLimitExceeded:
            raise AsyncError("Frame preparation took longer than 10 mins to create")
        except PipelineProcess.DoesNotExist:
            raise AsyncError("Record has been deleted")
        self.log('Pipeline Completed')
        return

class SExtractorProcessPipeline(PipelineProcess):
    """
    Detect objects in a FITS image using SExtractor
    """
    short_name = 'detect'
    long_name = 'Detect objects in an image using SExtractor'
    inputs = {
        'fits_file': {
            'default': None,
            'long_name': 'Filepath to image file to process'
        },
        'configs_dir':{
            'default': os.path.abspath(os.path.join('photometrics', 'configs')),
            'long_name' : 'Full path to SExtractor configuration files'
        },
        'datadir': {
            'default' : None,
            'long_name' : 'Directory for output data'
        },
        'desired_catalog' : {
            'default' : 'GAIA-DR3',
            'long_name' : 'Type of astrometric catalog desired'
        },
        'overwrite' : {
            'default' : False,
            'long_name' : 'Whether to ignore existing files/DB entries'
        },
        'catalog_type' : {
            'default' : 'FITS_LDAC',
            'long_name' : 'Type of output catalog to produce'
        },
        'dia' : {
            'default' : False,
            'long_name' : 'Whether to produce extra output products for DIA'
        }
    }

    class Meta:
        proxy = True

    def do_pipeline(self, tmpdir, **inputs):
        if not inputs.get('datadir'):
            out_path = tmpdir
        else:
            out_path = inputs.get('datadir')
        fits_file = inputs.get('fits_file')
        configs_dir = inputs.get('configs_dir')
        desired_catalog = inputs.get('desired_catalog')
        overwrite = inputs.get('overwrite', False)
        catalog_type = inputs.get('catalog_type', 'FITS_LDAC')
        dia = inputs.get('dia', False)

        try:
            filepath_or_status = self.setup(fits_file, desired_catalog, out_path, overwrite)
            print(f'filepath_or_status= {filepath_or_status} DIA? {dia}')
            if type(filepath_or_status) != int:
                filepath_or_status = self.process(filepath_or_status, configs_dir, out_path, catalog_type, dia)
                print(f'filepath_or_status2= {filepath_or_status}')
                if type(filepath_or_status) != int:
                    # # Find Block for original frame
                    block = find_block_for_frame(fits_file)
                    if block is None:
                        msg = f"Could not find block for fits frame {fits_file:}"
                        logger.error(msg)
                        self.log(msg)
                        raise NeoException(msg)

                    # # Check if we have a sitecode (none if this is a new instrument/telescope)
                    header, cattype = get_header(fits_file)
                    if header.get('site_code', None) is None:
                        msg = f"No sitecode found for fits frame {fits_file:}"
                        logger.error(msg)
                        self.log(msg)
                        raise NeoException(msg)

                    # # Create a new Frame entry for the new_ldac_catalog (e91_ldac.fits)
                    num_new_frames_created = make_new_catalog_entry(filepath_or_status, header, block)
                else:
                    raise AsyncError(f"SExtractor failed on {os.path.basename(fits_file)} (status {filepath_or_status})")
            elif filepath_or_status != 0:
                raise AsyncError(f"No image found for {os.path.basename(fits_file)} (status {filepath_or_status})")
        except NeoException as ex:
            logger.error('Error with source extraction: {}'.format(ex))
            self.log('Error with source extraction: {}'.format(ex))
            raise AsyncError('Error performing source extraction')
        except TimeLimitExceeded:
            raise AsyncError("Source extraction took longer than 10 mins to create")
        except PipelineProcess.DoesNotExist:
            raise AsyncError("Record has been deleted")
        self.log('Pipeline Completed')
        return

    def setup(self, fits_file, desired_catalog, dest_dir, overwrite=False):
        warnings.simplefilter('ignore', FITSFixedWarning)
        # # Open catalog, get header and check fit status
        # fits_header, junk_table, cattype = open_fits_catalog(fits_file, header_only=True)
        # try:
            # header = get_catalog_header(fits_header, cattype)
        # except FITSHdrException as e:
            # logger.error("Bad header for %s (%s)" % (fits_file, e))
            # return -1

        if overwrite is False:
            # Check for matching catalog (solved with desired astrometric reference catalog)
            catfilename = os.path.basename(fits_file).replace('.fits', '_ldac.fits')
            catalog_frames = Frame.objects.filter(filename=catfilename,
                                                  frametype__in=(Frame.BANZAI_LDAC_CATALOG, Frame.FITS_LDAC_CATALOG),
                                                  astrometric_catalog=desired_catalog)
            if len(catalog_frames) != 0:
                logger.info(f"Found reprocessed frame ({catalog_frames[0].filename:}) in DB")
                self.log(f"Found reprocessed frame ({catalog_frames[0].filename:}) in DB")
                ldac_filepath =  os.path.abspath(os.path.join(dest_dir, catalog_frames[0].filename))
                if os.path.exists(ldac_filepath) is True:
                    return 0
                else:
                    logger.info("but not on disk. continuing")
                    self.log("but not on disk. continuing")
        else:
            msg = "Overwriting, ignoring existing files/DB entries"
            logger.info(msg)
            self.log(msg)

        # Find image file for this catalog
        fits_filepath = find_matching_image_file(fits_file)
        if fits_filepath is None:
            logger.error("Could not open matching image %s for catalog %s" % ( fits_filepath, fits_file))
            return -1

        return fits_filepath

    def process(self, fits_file, configs_dir, dest_dir, catalog_type='FITS_LDAC', dia=False):

        # Make a new FITS_LDAC catalog from the frame
        self.log(f"Processing {fits_file:} with SExtractor")
        checkimage_types = []
        if dia is True:
            # Options needed for image subtraction
            checkimage_types = ['BACKGROUND_RMS', "-BACKGROUND", "BACKGROUND", "APERTURES"]
        if '-e91' in fits_file or '-ef' in fits_file:
            # No need to make rms or background images until we have a new
            # astrometric fit and -e92 files
            checkimage_types = []
        status, new_ldac_catalog = run_sextractor_make_catalog(configs_dir, dest_dir, fits_file, checkimage_type=checkimage_types, catalog_type=catalog_type)
        if status != 0:
            logger.error("Execution of SExtractor failed")
            self.log("Execution of SExtractor failed")
            return -4
        self.log(f"Produced {new_ldac_catalog:}")
        return new_ldac_catalog

class ScampProcessPipeline(PipelineProcess):
    """
    Refit astrometry for an object catalog using Scamp
    """
    short_name = 'scamp'
    long_name = 'Refit astrometry for an object catalog using Scamp'
    inputs = {
        'fits_file': {
            'default': None,
            'long_name': 'Filepath to image file to process'
        },
        'ldac_catalog': {
            'default': None,
            'long_name': 'Filepath to source catalog to process'
        },
        'configs_dir':{
            'default': os.path.abspath(os.path.join('photometrics', 'configs')),
            'long_name' : 'Full path to Scamp configuration files'
        },
        'datadir': {
            'default' : None,
            'long_name' : 'Directory for output data'
        },
        'desired_catalog' : {
            'default' : 'GAIA-DR3',
            'long_name' : 'Type of astrometric catalog desired'
        }
    }

    class Meta:
        proxy = True

    def do_pipeline(self, tmpdir, **inputs):
        if not inputs.get('datadir'):
            out_path = tmpdir
        else:
            out_path = inputs.get('datadir')
        fits_file = inputs.get('fits_file')
        ldac_catalog = inputs.get('ldac_catalog')
        configs_dir = inputs.get('configs_dir')
        desired_catalog = inputs.get('desired_catalog')

        try:
            refcat_or_status = self.setup(fits_file, ldac_catalog, out_path, desired_catalog)
            if type(refcat_or_status) != int:
                # Run SCAMP on the FITS-LDAC catalog to derive new astrometric fit
                status = self.process(ldac_catalog, configs_dir, out_path, refcat_or_status)
                if status == 0:
                    # Update WCS in FITS file with the results from the SCAMP fit
                    status, fits_file_output = self.update_wcs(fits_file, ldac_catalog, out_path)

                    fits_header, junk_table, cattype = open_fits_catalog(fits_file_output, header_only=True)
                    try:
                        header = get_catalog_header(fits_header, cattype)
                    except FITSHdrException as e:
                        logger.error(f"Bad header for {fits_file:} ({e:})")
                        self.log(f"Bad header for {fits_file:} ({e:})")
                        return -1
                    self.check_fit_rms(header, fits_file_output)

                    # # Find Block for original frame
                    block = find_block_for_frame(fits_file)
                    if block is None:
                        logger.error(f"Could not find block for fits frame {fits_file:}")
                        self.log(f"Could not find block for fits frame {fits_file:}")
                        return -3

                    # # Check if we have a sitecode (none if this is a new instrument/telescope)
                    if header.get('site_code', None) is None:
                        logger.error(f"No sitecode found for fits frame {fits_file:}")
                        self.log(f"No sitecode found for fits frame {fits_file:}")
                        return -4

                    # # Create a new Frame entry for the fits_file_output (e92.fits)
                    logger.info(f"Created Frame.NEOX_RED_FRAMETYPE entry for {os.path.basename(fits_file_output)}")
                    num_new_frames_created = make_new_catalog_entry(fits_file_output, header, block, frame_type=Frame.NEOX_RED_FRAMETYPE)

        except NeoException as ex:
            logger.error('Error with astrometric fit: {}'.format(ex))
            self.log('Error with astrometric fit: {}'.format(ex))
            raise AsyncError('Error performing astrometric fit')
        except TimeLimitExceeded:
            raise AsyncError("Astrometric fit took longer than 10 mins to create")
        except PipelineProcess.DoesNotExist:
            raise AsyncError("Record has been deleted")
        self.log('Pipeline Completed')
        return

    def setup(self, fits_file, catfile, dest_dir, desired_catalog):
        warnings.simplefilter('ignore', FITSFixedWarning)

        # Check for matching e92 FITS file (solved with desired astrometric reference catalog)
        fits_file_output = increment_red_level(fits_file)
        fitted_frames = Frame.objects.filter(filename=fits_file_output,
                                              frametype=Frame.NEOX_RED_FRAMETYPE,
                                              astrometric_catalog=desired_catalog)
        if len(fitted_frames) == 1:
            logger.info(f"Found reprocessed frame ({fitted_frames[0].filename:}) in DB")
            self.log(f"Found reprocessed frame ({fitted_frames[0].filename:}) in DB")
            fitted_filepath =  os.path.abspath(os.path.join(dest_dir, fitted_frames[0].filename))
            if os.path.exists(fitted_filepath) is True:
                return 0
            else:
                logger.info("but not on disk. continuing")
                self.log("but not on disk. continuing")
        elif len(fitted_frames) > 1:
            logger.warning("Multiple refitted Frames found!?")

        # Open catalog, get header
        fits_header, junk_table, cattype = open_fits_catalog(catfile, header_only=True)
        print(catfile, cattype)
        try:
            header = get_catalog_header(fits_header, cattype)
        except FITSHdrException as e:
            logger.error("Bad header for %s (%s)" % (catfile, e))
            return -1

        rmag_limit="<=18.0"
        if "2m0" in header['tel_id'] or "2m4" in header['tel_id']:
            # Deepen catalog for larger diameter/smaller FOV telescopes
            rmag_limit="<=20.5"
        refcat, num_ref_srcs = get_reference_catalog(dest_dir, header['field_center_ra'],
            header['field_center_dec'], header['field_width'], header['field_height'],
            cat_name=desired_catalog, rmag_limit=rmag_limit, epoch=header['obs_midpoint'])
        if refcat is None or num_ref_srcs is None:
            logger.error(f"Could not obtain reference catalog for fits frame {catfile:}")
            return -6

        return refcat

    def process(self, new_ldac_catalog, configs_dir, dest_dir, refcat):

        scamp_status = run_scamp(configs_dir, dest_dir, new_ldac_catalog, refcatalog=refcat)
        self.log(f"Return status for scamp: {scamp_status:}")
        logger.info("Return status for scamp: {}".format(scamp_status))
        if scamp_status != 0:
            logger.error("Execution of Scamp failed")
            self.log("Execution of Scamp failed")
        return scamp_status

    def update_wcs(self, fits_file, new_ldac_catalog, dest_dir):
        """Update the WCS information in <fits_file> using the information
        from the SCAMP output in the <new_ldac_catalog>.head and 'scamp.xml'
        files inside <dest_dir>"""

        scamp_file = os.path.basename(new_ldac_catalog).replace('.fits', '.head' )
        scamp_file = os.path.join(dest_dir, scamp_file)
        scamp_xml_file = os.path.basename(new_ldac_catalog).replace('.fits', '.xml' )
        scamp_xml_file = os.path.join(dest_dir, scamp_xml_file)
        # Update WCS in image file
        # Strip off now unneeded FITS extension
        fits_file = fits_file.replace('[SCI]', '')
        # Get new output filename
        fits_file_output = increment_red_level(fits_file)
        fits_file_output = os.path.join(dest_dir, fits_file_output.replace('[SCI]', ''))
        logger.info(f"Updating refitted WCS in image file: {fits_file:}. Output to: {fits_file_output:}")
        self.log(f"Updating refitted WCS in image file: {fits_file:}. Output to: {fits_file_output:}")
        status, new_header = updateFITSWCS(fits_file, scamp_file, scamp_xml_file, fits_file_output)
        logger.info(f"Return status for updateFITSWCS: {status:}")
        self.log(f"Return status for updateFITSWCS: {status:}")
        return status, fits_file_output

    def check_fit_rms(self, header, fits_file):
        """Warn (module logger and pipeline log) if a good astrometric fit in the
        parsed <header> has a reference RMS above MAX_GOOD_ASTROMETRIC_RMS.
        Returns True if a warning was issued."""

        rms = header.get('astrometric_fit_rms', None)
        if header.get('astrometric_fit_status', None) != 0 or rms is None or rms <= MAX_GOOD_ASTROMETRIC_RMS:
            return False
        msg = (f"Astrometric fit RMS of {rms:.3f}\" for {os.path.basename(fits_file)} against "
               f"{header.get('astrometric_catalog', 'unknown catalog')} exceeds {MAX_GOOD_ASTROMETRIC_RMS}\"; "
               f"check the reference catalog epoch (WCSREPOC={header.get('astrometric_epoch', None)})")
        logger.warning(msg)
        self.log(msg)
        return True

class ZeropointProcessPipeline(PipelineProcess):
    """
    Determine zeropoint for a frame
    """
    short_name = 'zp'
    long_name = 'Determine zeropoint for a frame'
    inputs = {
        'ldac_catalog': {
            'default': None,
            'long_name': 'Filepath to source catalog to process'
        },
        'catalog_type': {
            'default': 'BANZAI_LDAC',
            'long_name': 'Type of source catalog'
        },
        'zeropoint_tolerance':{
            'default': 0.1,
            'long_name' : 'Standard deviation of zeropoint acceptable for good fit'
        },
        'desired_catalog' : {
            'default' : 'PS1',
            'long_name' : 'Type of photometric catalog desired'
        },
        'new_method' : {
            'default' : True,
            'long_name' : 'Whether to use the new ZP method via calviacat'
        },
        'color_const' : {
            'default' : False,
            'long_name' : 'Whether to use a constant color or fit for it'
        },
        'solar' : {
            'default' : True,
            'long_name' : 'Whether to use restrict to solar-like colors of calib stars'
        }
    }

    class Meta:
        proxy = True

    def do_pipeline(self, tmpdir, **inputs):

        catfile = inputs.get('ldac_catalog')
        catalog_type = inputs.get('catalog_type')
        phot_cat_name = inputs.get('desired_catalog')
        std_zeropoint_tolerance = inputs.get('zeropoint_tolerance')
        color_const = inputs.get('color_const', False)
        solar = inputs.get('solar', True)

        try:

            num_in_table = 0
            num_sources_created = 0
            avg_zeropoint = None
            C = None
            std_zeropoint = None
            min_matches = None
            if '-ef' in catfile:
                # Wee FLI fields, reduce min_matches, set constant color
                min_matches = 4
                color_const = True
                solar = False

            header, table, refcat = self.setup(catfile, catalog_type, phot_cat_name, min_matches=min_matches)

            if header and table and refcat:
                if header['astrometric_fit_status'] > 0 or (header['astrometric_fit_rms'] <= 0 and header['astrometric_fit_nstars'] != 4):
                    self.log("Bad astrometric fit detected; cannot calibrate")
                    logger.error("Bad astrometric fit detected; cannot calibrate")
                    return
                cal_filter = map_filter_to_calfilter(header['filter'])
                if cal_filter is None:
                    self.log(f"This filter ({header['filter']}) is not calibrateable")
                    logger.error(f"This filter ({header['filter']}) is not calibrateable")
                    return
                # Cross match with reference catalog and compute zeropoint
                logger.info(f"Calibrating {header['filter']} instrumental mags. with {cal_filter} using {phot_cat_name} color_const= {color_const} solar= {solar}")
                zp_aperture_index = None
                zp_aperture_pix = None
                if table['obs_mag'].ndim == 2:
                    # Multi-aperture catalog: which column to fit, and its radius, come from the
                    # SExtractor config beside the catalog (the catalog only records four apertures)
                    aperture_diameters, zp_aperture_index = get_catalog_apertures(catfile, header, table)
                    zp_aperture_pix = aperture_diameters[zp_aperture_index] / 2.0
                    header['zp_aperture_index'] = zp_aperture_index
                    logger.info(f"Multi-aperture catalog: fitting aperture {zp_aperture_index} ({zp_aperture_pix} px radius) of {aperture_diameters}")
                avg_zeropoint, std_zeropoint, C, cal_color = self.cross_match_and_zp(table, refcat, \
                    std_zeropoint_tolerance, cal_filter, header['filter'], color_const, solar, zp_aperture_index=zp_aperture_index)
                logger.info(f"New zp={avg_zeropoint:} +/- {std_zeropoint:} {C:}")
                self.log(f"New zp={avg_zeropoint:} +/- {std_zeropoint:} {C:}")

                # if crossmatch is good, update new zeropoint
                if std_zeropoint is not None and std_zeropoint < std_zeropoint_tolerance:
                    logger.debug("Got good zeropoint - updating header")
                    header['color_used'] = 'N/A'
                    header['color'] = -99
                    header['color_err'] = 0.00
                    if color_const is False:
                        header['color_used'] = cal_color
                        header['color'] = C
                        header['color_err'] = -99
                    logger.debug("Calling update_zeropoint")
                    header, table = update_zeropoint(header, table, avg_zeropoint, std_zeropoint, include_zperr=False,
                                                     zp_aperture_pix=zp_aperture_pix)

                    # get the fits filename from the catfile in order to get the Block from the Frame
                    if 'e91_ldac.fits' in os.path.basename(catfile):
                        red_level = 91
                        fits_file = os.path.basename(catfile.replace('e91_ldac.fits', 'e91.fits'))
                    elif 'e92_ldac.fits' in os.path.basename(catfile):
                        red_level = 92
                        update_frame_type = "BANZAI"
                        update_catalog_type = "BANZAI_LDAC"
                        fits_file = os.path.basename(catfile.replace('e92_ldac.fits', 'e92.fits'))
                    elif 'e72_ldac.fits' in os.path.basename(catfile):
                        red_level = 72
                        update_frame_type = "SWOPE"
                        update_catalog_type = "SWOPE_LDAC"
                        fits_file = os.path.basename(catfile.replace('e72_ldac.fits', 'e72.fits'))
                    elif 'e62_ldac.fits' in os.path.basename(catfile):
                        red_level = 62
                        update_frame_type = "MRO"
                        update_catalog_type = "MRO_LDAC"
                        fits_file = os.path.basename(catfile.replace('e62_ldac.fits', 'e62.fits'))
                    else:
                        red_level = 99
                        fits_file = os.path.basename(catfile)

                    fits_filepath = os.path.join(os.path.dirname(catfile), fits_file)

                    # update the zeropoint computed above in a new Frame DB entry for the e92 frame
                    # Keep the Gaia release the astrometric fit recorded in the header (WCCATTYP)
                    ast_cat_name = header.get('astrometric_catalog', None)
                    if ast_cat_name not in GAIA_CATALOG_EPOCHS:
                        ast_cat_name = 'GAIA-DR3'
                    header['astrometric_catalog'] = ast_cat_name
                    header['photometric_catalog'] = phot_cat_name
                    logger.debug("Calling update_frame_zeropoint")
                    frame = update_frame_zeropoint(header, ast_cat_name, phot_cat_name, frame_filepath=fits_filepath, frame_type=Frame.NEOX_RED_FRAMETYPE)

                    # Write updated photometric calibration keywords to FITS header of eX2.fits file
                    logger.debug(f"Calling updateFITScalib for e{red_level}")
                    status, new_fits_header = updateFITScalib(header, fits_filepath, update_frame_type)

                    # Write updated photometric calibration keywords to FITS header of eX2_ldac.fits catalog file
                    logger.debug(f"Calling updateFITScalib for e{red_level}_ldac")
                    status, new_fits_header = updateFITScalib(header, catfile, update_catalog_type)

                    # Also update the zeropoint in DIA files if they exist (e.g. e92.apers, e92.bkgd, e92.bkgsub,
                    #  e92.rms)
                    dia_files = ['.apers.fits', '.bkgd.fits', '.bkgsub.fits', '.rms.fits']
                    for check_suffix in dia_files:
                        dia_file = fits_filepath.replace('.fits', check_suffix)
                        if os.path.exists(dia_file):
                            logger.debug(f"Calling updateFITScalib for {dia_file:}")
                            status, _ = updateFITScalib(header, dia_file, update_frame_type)
                            if status != 0:
                                logger.warning(f"updateFITScalib failed for {dia_file:} with status {status:}")
                                self.log(f"updateFITScalib failed for {dia_file:} with status {status:}")
                    # update the zeropoint computed above in the CATALOG file Frame
                    logger.debug("Calling update_frame_zeropoint (2)")
                    frame_cat = update_frame_zeropoint(header, ast_cat_name, phot_cat_name, frame_filepath=catfile, frame_type=Frame.BANZAI_LDAC_CATALOG)

                    # store the CatalogSources
                    logger.debug("Calling get_or_create_CatalogSources")
                    num_sources_created, num_in_table = get_or_create_CatalogSources(table, frame, header)
                else:
                    logger.warning("Didn't get good zeropoint - not updating header")
                    self.log("Didn't get good zeropoint - not updating header")
            else:
                logger.warning(f"Could not open {catfile:}")
                self.log(f"Could not open {catfile:}")


        except NeoException as ex:
            logger.error('Error with zeropoint determination: {}'.format(ex))
            self.log('Error with zeropoint determination: {}'.format(ex))
            raise AsyncError('Error performing zeropoint determination')
        except TimeLimitExceeded:
            raise AsyncError("Zeropoint determination took longer than 10 mins to create")
        except PipelineProcess.DoesNotExist:
            raise AsyncError("Record has been deleted")
        self.log('Pipeline Completed')
        return

    def setup(self, catfile, catalog_type, phot_cat_name, max_records=None, match_limit=None, min_matches=None):
        """Open the catalog file <catfile> of type <catalog_type> and search
        for a calibration catalog that covers the pointing.
        Optionally [max_records], [match_limit] and [min_matches] can be passed
        in and will be passed onto the calviacat.Catalog constructor.
        The header, source table and calibration DB object are returned.
        """

        refcat = None

        datadir = os.path.join(os.path.dirname(catfile), '')

        # flag_filter=7 allows all of:
        #Value  Meaning
        #1      aperture photometry is likely to be biased by neighboring sources or by more than 10% of bad pixels in any aperture
        #2      the object has been deblended
        #4      at least one object pixel is saturated
        # but not:
        #8      the isophotal footprint of the detected object is truncated (too close to an image boundary)
        # or more serious problems (object corruption or memory overflow)

        header, table = extract_catalog(catfile, catalog_type, flag_filter=7)
        if header and table:
            logger.info(f"ZP setup: {header['fwhm']}")
            db_filename = self.create_caldb_filename(datadir, header, phot_cat_name)

            kwargs = {}
            if max_records is not None:
                kwargs['max_records'] = max_records
            if match_limit is not None:
                kwargs['match_limit'] = match_limit
            if min_matches is not None:
                kwargs['min_matches'] = min_matches
            # Create or load calviacat catalog
            if phot_cat_name == 'PS1':
                refcat = cvc.PanSTARRS1(db_filename, **kwargs)
            elif phot_cat_name == 'REFCAT2':
                refcat = cvc.RefCat2(db_filename, **kwargs)
            elif phot_cat_name == 'GAIA-DR2' or phot_cat_name == 'GAIA-DR3':
                if phot_cat_name == 'GAIA-DR3':
                    kwargs['dr'] = 'dr3'
                refcat = cvc.Gaia(db_filename, **kwargs)
            elif phot_cat_name == 'SkyMapper':
                refcat = cvc.SkyMapper(db_filename, **kwargs)
            else:
                logger.error(f"Unknown reference catalog {phot_cat_name:}. Must be one of PS1, REFCAT2, GAIA-DR2, GAIA-DR3, SkyMapper")
        return header, table, refcat

    def create_caldb_filename(self, datadir, header, phot_cat_name, dbg=False):
        db_filename = existing_catalog_coverage(datadir, header['field_center_ra'], header['field_center_dec'], header['field_width'], header['field_height'], phot_cat_name, '*.db', dbg)
        created = False
        if db_filename is None:
            # Add 25% to passed width and height in lieu of actual calculation of extent
            # of a series of frames
            set_width = header['field_width']
            set_height = header['field_height']
            units = set_width[-1]
            try:
                ref_width = float(set_width[:-1]) * 1.25
                ref_width = "{:.1f}{}".format(ref_width, units)
            except ValueError:
                ref_width = set_width
            units = set_height[-1]
            try:
                ref_height = float(set_height[:-1]) * 1.25
                ref_height = "{:.1f}{}".format(ref_height, units)
            except ValueError:
                ref_height = set_height

            # Rewrite name of catalog to include position and size
            refcat_filename = "{}_{ra:.2f}{dec:+.2f}_{width}x{height}.db".format(phot_cat_name, ra=header['field_center_ra'], dec=header['field_center_dec'], width=ref_width, height=ref_height)
            db_filename = os.path.join(datadir, refcat_filename)
            created = True

        prefix = "Created" if created else "Retrieved"
        self.log(f"{prefix:} DB file {db_filename:}")
        return db_filename

    def cross_match_and_zp(self, table, refcat, std_zeropoint_tolerance, cal_filter, obs_filter, color_const=True, solar=True, zp_aperture_index=None):

        phot = table[table['flags'] == 0]  # clean LCO catalog
        lco = coord.SkyCoord(phot['obs_ra'], phot['obs_dec'], unit='deg')

        if len(refcat.search(lco)[0]) < 500:
            start = time.time()
            refcat.fetch_field(lco)
            end = time.time()
            logger.debug(f"TIME: refcat.fetch_field took {end-start:.1f} seconds")
            num_refcat_srcs = len(refcat.search(lco)[0])
            if num_refcat_srcs == 0:
                # fetch_field() only logs on failure, so this is the first point an outage of the
                # catalog service (or a field outside the catalog's coverage) can be detected. Fail
                # the step rather than carrying on to an uncalibrated frame.
                raise NeoException(f"No {refcat.__class__.__name__} sources after fetching field; catalog service down or no coverage here?")
            logger.debug(f"{num_refcat_srcs} {refcat.__class__.__name__} sources in field after fetch")

        start = time.time()
        retstatus = refcat.xmatch(lco)
        if retstatus is not None:
            objids, distances = retstatus
        else:
            logger.warning("Crossmatching failed")
            return None, None, None, None
        end = time.time()
        logger.debug(f"TIME: cvc cross_match took {end-start:.1f} seconds")

        # cross_match can be a very slow process which can cause
        # the DB connection to time out. If we reset and explicitly close the
        # connection, Django will auto-reconnect.
        reset_database_connection()

        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message='divide by zero encountered')
            start = time.time()
            inst_mag = phot['obs_mag']
            if len(inst_mag.shape) == 2:
                # Multi-aperture catalog: one column per PHOT_APERTURES entry; the caller says which
                # one to fit (do_pipeline reads it from the SExtractor config beside the catalog)
                if zp_aperture_index is None:
                    raise NeoException("Multi-aperture catalog but no zeropoint aperture index given")
                inst_mag = inst_mag[:, zp_aperture_index]

            gmi_limits = [0.2, 3.0]
            if solar is True:
                sol_gmi_col = 0.55
                gmi_limits = [sol_gmi_col-0.2, sol_gmi_col+0.2]

            if color_const is True:
                avg_zeropoint, C, std_zeropoint, r, gmi = refcat.cal_constant(objids, inst_mag, cal_filter, gmi_lim=gmi_limits)
                cal_color_term = 'g-i' # Fixed/held constant
            else:
                if cal_filter == 'g':
                    logger.debug("Resetting cal_filter to r")
                    cal_filter = 'r'
                cal_color_term = 'g-' + cal_filter
                if obs_filter == 'w' and solar is False:
                    gmi_limits = [0.5, 1.5]
                avg_zeropoint, C, std_zeropoint, r, gmr, gmi = refcat.cal_color(objids, inst_mag, cal_filter, cal_color_term, gmi_lim=gmi_limits)
            end = time.time()
        logger.debug(f"TIME: compute_zeropoint took {end-start:.1f} seconds")
        logger.debug(f"New zp={avg_zeropoint:} +/- {std_zeropoint:} {r.count():} {C:}")

        return avg_zeropoint, std_zeropoint, C, cal_color_term
