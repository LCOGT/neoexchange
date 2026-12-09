import os
import tempfile
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from core.models.async_process import ASYNC_STATUS_CREATED, ASYNC_STATUS_FAILED


class TestRunPipelineSummarize(TestCase):

    def setUp(self):
        # Imported here, not at module level: the pipeline proxy models register in an app without
        # migrations, which breaks test database creation if they exist before the DB is set up
        from core.management.commands.run_pipeline import Command
        from pipelines.processdata import ScampProcessPipeline, ZeropointProcessPipeline

        self.ScampProcessPipeline = ScampProcessPipeline
        self.ZeropointProcessPipeline = ZeropointProcessPipeline
        self.stdout = StringIO()
        self.command = Command(stdout=self.stdout)

    def test_tallies_statuses_and_lists_failures(self):
        ScampProcessPipeline, ZeropointProcessPipeline = self.ScampProcessPipeline, self.ZeropointProcessPipeline
        ok_fit = ScampProcessPipeline.objects.create(identifier='scamp__1', status=ASYNC_STATUS_CREATED)
        ok_zp = ZeropointProcessPipeline.objects.create(identifier='zp__1', status=ASYNC_STATUS_CREATED)
        bad_zp = ZeropointProcessPipeline.objects.create(identifier='zp__2', status=ASYNC_STATUS_FAILED,
                                                         failure_message='Error performing zeropoint determination')
        pending_zp = ZeropointProcessPipeline.objects.create(identifier='zp__3')
        processes = [('frame-0001-e91.fits', 'proc-astromfit', ok_fit.pk),
                     ('frame-0001-e91.fits', 'proc-zeropoint', ok_zp.pk),
                     ('frame-0002-e91.fits', 'proc-zeropoint', bad_zp.pk),
                     ('frame-0003-e91.fits', 'proc-zeropoint', pending_zp.pk)]

        num_failures = self.command.summarize(processes)

        self.assertEqual(2, num_failures)
        output = self.stdout.getvalue()
        self.assertIn('proc-astromfit : 1 complete\n', output)
        self.assertIn('proc-zeropoint : 1 complete, 1 failed, 1 pending\n', output)
        self.assertIn('2 steps did not complete', output)
        self.assertIn('frame-0002-e91.fits proc-zeropoint: failed Error performing zeropoint determination\n', output)
        self.assertIn('frame-0003-e91.fits proc-zeropoint: pending\n', output)
        self.assertNotIn('frame-0001', output.split('did not complete')[1])

    def test_all_complete_lists_nothing(self):
        ok_zp = self.ZeropointProcessPipeline.objects.create(identifier='zp__1', status=ASYNC_STATUS_CREATED)

        num_failures = self.command.summarize([('frame-0001-e91.fits', 'proc-zeropoint', ok_zp.pk)])

        self.assertEqual(0, num_failures)
        self.assertNotIn('did not complete', self.stdout.getvalue())


class TestRunPipelineCatalogs(TestCase):
    """The astrometric and photometric reference catalogs given to run_pipeline
    must reach the right pipeline steps"""

    def setUp(self):
        # Imported here, not at module level: see TestRunPipelineSummarize
        from core.management.commands.run_pipeline import Command
        from core.models import PipelineProcess

        self.PipelineProcess = PipelineProcess
        self.command = Command(stdout=StringIO())
        self.temp_dir = tempfile.mkdtemp(prefix='tmp_neox_')
        self.fits_file = os.path.join(self.temp_dir, 'cpt1m010-fa16-20220731-0146-e91.fits')

    def tearDown(self):
        os.rmdir(self.temp_dir)

    def run_command(self, *args):
        """Run the command on one frame without sending anything to dramatiq and
        return the 'desired_catalog' input of each step created, in order"""
        module = 'core.management.commands.run_pipeline'
        with patch(module + '.determine_images_and_catalogs', return_value=([self.fits_file], [])), \
                patch(module + '.run_pipeline'), patch(module + '.pipeline'), \
                patch.object(self.command, 'wait_for_processes', return_value=0):
            call_command(self.command, '--datadir', self.temp_dir, *args)
        return [(pipe.identifier.split('__')[0], pipe.inputs_dict().get('desired_catalog'))
                for pipe in self.PipelineProcess.objects.order_by('pk')]

    def test_defaults(self):
        catalogs = self.run_command()

        # proc-prepare has no catalog input; the first proc-extract (of the e91 frame) keeps its default
        self.assertEqual([('prepare', None), ('detect', 'GAIA-DR3'), ('scamp', 'GAIA-DR3'), ('detect', 'GAIA-DR3'), ('zp', 'GAIA-DR3')], catalogs)

    def test_astrometric_catalog(self):
        catalogs = self.run_command('--astrom_refcat', 'GAIA-DR4')

        self.assertEqual([('prepare', None), ('detect', 'GAIA-DR3'), ('scamp', 'GAIA-DR4'), ('detect', 'GAIA-DR4'), ('zp', 'GAIA-DR3')], catalogs)

    def test_astrometric_and_photometric_catalogs(self):
        catalogs = self.run_command('--astrom_refcat', 'GAIA-DR4', '--refcat', 'PS1')

        self.assertEqual([('prepare', None), ('detect', 'GAIA-DR3'), ('scamp', 'GAIA-DR4'), ('detect', 'GAIA-DR4'), ('zp', 'PS1')], catalogs)

    def test_unknown_astrometric_catalog(self):
        with self.assertRaises(CommandError) as cm:
            self.run_command('--astrom_refcat', 'PS1')

        self.assertIn("invalid choice: 'PS1'", str(cm.exception))
        self.assertEqual(0, self.PipelineProcess.objects.count())
