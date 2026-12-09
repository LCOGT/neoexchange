import argparse
import os
import time
from collections import Counter
from datetime import datetime

from django.core.management.base import BaseCommand, CommandError
from dramatiq import pipeline

from core.models import PipelineProcess
from core.models.async_process import ASYNC_STATUS_CREATED, ASYNC_TERMINAL_STATES
from core.tasks import run_pipeline
from core.views import determine_images_and_catalogs
from photometrics.catalog_subs import GAIA_CATALOG_EPOCHS


class Command(BaseCommand):

    help = 'Start at a pipeline runner'

    def str2bool(self, v):
        if isinstance(v, bool):
            return v
        if v.lower() in ('yes', 'true', 't', 'y', '1'):
            return True
        elif v.lower() in ('no', 'false', 'f', 'n', '0'):
            return False
        else:
            raise argparse.ArgumentTypeError('Boolean value expected')

    def parse_date(self, v):
        try:
            return datetime.strptime(v, '%Y%m%d')
        except ValueError:
            raise argparse.ArgumentTypeError(f"'{v}' is not a date of the form YYYYMMDD")

    def add_arguments(self, parser):
        default_path = os.path.join(os.path.sep, 'data', 'eng', 'rocks')
        default_tempdir = 'Temp_cvc'
        parser.add_argument('--date', type=self.parse_date, default=datetime.utcnow(), help='Date of the data to process (YYYYMMDD; default: today)')
        parser.add_argument('--datadir', action="store", default=default_path, help='Path for processed data (e.g. /data/eng/rocks)')
        parser.add_argument('--refcat',
                    default='GAIA-DR3',
                    const='GAIA-DR3',
                    nargs='?',
                    choices=['GAIA-DR3', 'GAIA-DR2', 'PS1', 'REFCAT2', 'SkyMapper'],
                    help='Photometric reference catalog for the zeropoint: choice of GAIA-DR3, GAIA-DR2, PS1, REFCAT2, SkyMapper (default: %(default)s)')
        parser.add_argument('--astrom_refcat', default='GAIA-DR3', choices=sorted(GAIA_CATALOG_EPOCHS),
                    help='Astrometric reference catalog for the WCS fit: choice of %(choices)s (default: %(default)s)')
        parser.add_argument('--tempdir', action="store", default=default_tempdir, help=f'Temporary processing directory name (e.g. {default_tempdir}')
        parser.add_argument('--zp_tolerance', type=float, default=0.1, help='Tolerance on zeropoint std.dev for a good fit (default: %(default)s) mag')
        parser.add_argument('--overwrite', default=False, action='store_true', help='Whether to ignore existing files/DB entries and overwrite')
        parser.add_argument('--color_const', default=False, type=self.str2bool, nargs='?', const=True, help='Whether to assume a constant color or fit for color term %(default)s')
        parser.add_argument('--solar', default=True, type=self.str2bool, nargs='?', const=True, help='Whether to only include stars of near-solar (+/-0.2 mag) color %(default)s')
        parser.add_argument('--dia', default=False, type=self.str2bool, nargs='?', const=True, help='Whether to process for DIA and produce extra imagetypes %(default)s')
        parser.add_argument('--filename', action="store", help="Specific filename to reduce")

    def file_mapping(self, origin='LCO'):
        mapping = {'LCO' : { 'proc-astromfit' : ('e91.fits', 'e91_ldac.fits'),
                             'proc-extract' : ('e91.fits', 'e92.fits'),
                             'proc-zeropoint' : ('e91.fits', 'e92_ldac.fits'),
                             'final_catalog_type' : 'BANZAI_LDAC'
                           },
                   'SWOPE' : { 'proc-astromfit' : ('.fits', '_ldac.fits'),
                               'proc-extract' : ('.fits', '-e72.fits'),
                               'proc-zeropoint' : ('.fits', '-e72_ldac.fits'),
                               'final_catalog_type' : 'SWOPE_LDAC'
                           },
                   'MRO'  : { 'proc-astromfit' : ('e61.fits', 'e61_ldac.fits'),
                              'proc-extract' : ('e61.fits', 'e62.fits'),
                              'proc-zeropoint' : ('e61.fits', 'e62_ldac.fits'),
                              'final_catalog_type' : 'MRO_LDAC'
                           },
                  }
        return mapping[origin]

    def handle(self, *args, **options):
        # Path to directory containing some e91 BANZAI files
        dataroot = options['datadir']

        obs_date = options['date'].strftime('%Y%m%d')

        # Check for valid dataroot. Try original `dataroot`, then `dataroot/obs_date`
        if os.path.exists(dataroot) is False:
            dataroot2 = os.path.join(dataroot, obs_date)
            if os.path.exists(dataroot2) is False:
                raise CommandError(f"Dataroot {dataroot} or {dataroot2} don't exist. Halting")
            else:
                dataroot = dataroot2

        # Ensure trailing slash is present
        dataroot = os.path.join(dataroot, '')
        fits_files, _ = determine_images_and_catalogs(self, dataroot, red_level='e91') # red_level must be null to pickup Swope/MRO data

        if fits_files is None or len(fits_files) == 0:
            # XXX maybe do a new call to determine_images_and_catalogs() with red_level=''
            # to pick up non-LCO data before rechecking ?
            raise CommandError(f"No FITS files found in {dataroot}")

        catalog_type = 'FITS_LDAC' # 'FITS_LDAC_MULTIAPER'
        if '-ef' in fits_files[0]:
            catalog_type = 'FITS_LDAC_MULTIAPER'

        origin = 'LCO'
        if 'rccd' in fits_files[0]:
            origin = 'SWOPE'
        elif 'fm2' in fits_files[0]:
            origin = 'MRO'
        mapping = self.file_mapping(origin)
        # Process all files through all pipeline steps
        if options['filename']:
            # Specific filename wanted, loop through and see if it's there
            fits_files = [f for f in fits_files if options['filename'] in f]
            if not fits_files:
                raise CommandError(f"Specific filename {options['filename']} not found in directory")
            print(f"Filtered down to {len(fits_files)} FITS files")
        processes = []
        for fits_filepath in fits_files:
            # fits_filepath is the full path including the dataroot and obs_date e.g. /apophis/eng/rocks/20220731/cpt1m010-fa16-20220731-0146-e91.fits
            # fits_file is the basename e.g. cpt1m010-fa16-20220731-0146-e91.fits
            fits_file = os.path.basename(fits_filepath)
            steps = [{
                        'name'   : 'proc-prepare',
                        'inputs' : {'fits_file':fits_filepath,
                                    'origin': origin}
                    },
                    {
                        'name'   : 'proc-extract',
                        'inputs' : {'fits_file':fits_filepath,
                                   'datadir': os.path.join(dataroot, options['tempdir']),
                                   'overwrite' : options['overwrite'],
                                   'catalog_type' : catalog_type,
                                   'dia' : options['dia']}
                    },
                    {
                        'name'   : 'proc-astromfit',
                        'inputs' : {'fits_file' : fits_filepath,
                                    'ldac_catalog' : os.path.join(dataroot, options['tempdir'], fits_file.replace(mapping['proc-astromfit'][0], mapping['proc-astromfit'][1])),
                                    'datadir' : os.path.join(dataroot, options['tempdir']),
                                    'desired_catalog' : options['astrom_refcat']
                                    }
                    },
                    {
                        'name'   : 'proc-extract',
                        'inputs' : {'fits_file': os.path.join(dataroot, options['tempdir'], fits_file.replace(mapping['proc-extract'][0], mapping['proc-extract'][1])),
                                   'datadir': os.path.join(dataroot, options['tempdir']),
                                   'desired_catalog' : options['astrom_refcat'],
                                   'overwrite' : options['overwrite'],
                                   'catalog_type' : catalog_type,
                                   'dia' : options['dia']}
                    },
                    {
                        'name'   : 'proc-zeropoint',
                        'inputs' : {'ldac_catalog' : os.path.join(dataroot, options['tempdir'], fits_file.replace(mapping['proc-zeropoint'][0], mapping['proc-zeropoint'][1])),
                                    'datadir' : os.path.join(dataroot, options['tempdir']),
                                    'zeropoint_tolerance' : options['zp_tolerance'],
                                    'catalog_type' : mapping['final_catalog_type'],
                                    'desired_catalog' : options['refcat'],
                                    'color_const' : options['color_const'],
                                    'solar' : options['solar']
                                    }
                    }]
            self.stdout.write(f"Running pipeline on {fits_file}, producing {catalog_type} catalogs:")

            pipes = []
            for step in steps:
                pipeline_cls = PipelineProcess.get_subclass(step['name'])
                inputs = {f: pipeline_cls.inputs[f]['default'] for f in pipeline_cls.inputs}
                inputs.update(step['inputs'])
                self.stdout.write(f"  Performing pipeline step {step['name']}")
                pipe = pipeline_cls.create_timestamped(inputs)
                processes.append((fits_file, step['name'], pipe.pk))
                pipes.append(run_pipeline.message_with_options(args=[pipe.pk, step['name']], pipe_ignore=True))
            pipeline(pipes).run()
        self.stdout.write("Waiting for pipelines to complete")
        self.wait_for_processes(processes, timeout=180*len(fits_files))
        self.summarize(processes)

    def wait_for_processes(self, processes, timeout, poll_interval=10):
        """Poll the PipelineProcess rows in <processes> (a list of (fits_file, step name, pk)
        tuples) until every one is in a terminal status or <timeout> seconds have passed.
        The dramatiq results backend is deliberately not used: its results expire after
        `result_ttl` (60 s in settings), long before a sequential wait over many runners
        gets to them, so `get_result()` would block for the whole timeout.
        Returns the number of steps that had not finished."""

        pks = [pk for _, _, pk in processes]
        deadline = time.monotonic() + timeout
        while True:
            remaining = PipelineProcess.objects.filter(pk__in=pks).exclude(status__in=ASYNC_TERMINAL_STATES).count()
            if remaining == 0:
                return 0
            if time.monotonic() >= deadline:
                self.stderr.write(f"Gave up waiting for pipelines to complete after {timeout} s "
                                  f"({remaining} of {len(pks)} steps not finished)")
                return remaining
            time.sleep(poll_interval)

    def summarize(self, processes):
        """Write a per-step tally of the final status of the PipelineProcesses
        in <processes> (a list of (fits_file, step name, pk) tuples) and list the
        steps that did not complete, so a partially processed night is visible
        at the prompt rather than only in the worker logs.
        Returns the number of steps that did not complete."""

        pks = [pk for _, _, pk in processes]
        results = {pk: (status, msg) for pk, status, msg in
                   PipelineProcess.objects.filter(pk__in=pks).values_list('pk', 'status', 'failure_message')}
        tally = {}
        failures = []
        for fits_file, step_name, pk in processes:
            status, msg = results.get(pk, ('missing', ''))
            tally.setdefault(step_name, Counter())[status] += 1
            if status != ASYNC_STATUS_CREATED:
                failures.append((fits_file, step_name, status, msg))

        self.stdout.write("Completed. Pipeline step status:")
        for step_name, counts in tally.items():
            counts_str = ', '.join(f"{n} {status}" for status, n in sorted(counts.items()))
            self.stdout.write(f"  {step_name:15s}: {counts_str}")
        if failures:
            self.stdout.write(f"{len(failures)} steps did not complete (rerun with --overwrite once the cause is fixed):")
            for fits_file, step_name, status, msg in failures:
                self.stdout.write(f"  {fits_file} {step_name}: {status} {msg}".rstrip())
        return len(failures)
