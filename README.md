## NEO Exchange

Portal for scheduling observations of NEOs (and other Solar System objects) using Las Cumbres Observatory. Described and published in Lister, Gomez, Chatelain, Greenstreet et al. 2021, Icarus, [doi:10.1016/j.icarus.2021.114387](https://ui.adsabs.harvard.edu/link_gateway/2021Icar..36414387L/doi:10.1016/j.icarus.2021.114387).

<a href="https://ascl.net/2311.005"><img src="https://img.shields.io/badge/ascl-2311.005-blue.svg?colorB=262255" alt="ascl:2311.005" /></a>

## History

### 3.17.5
* Reduce the load from web crawlers, which was causing worker timeouts and site outages:
  * Disallow the spectroscopic feasibility, measurement and scheduling pages in robots.txt
  * Cache the solar radio flux used by the spectroscopic feasibility page instead of fetching it on every request
  * Cache the home page's list of new targets for 2 minutes

### 3.17.4
* Stop reporting Http404s to Rollbar 
* Add robots.txt to keep crawlers off HORIZONS-backed and plot pages
* Return None instead of raising when JPL HORIZONS returns an HTTP error (Fixes #677)

### 3.17.3
* Add fix for attempted SQL injection attacks through the paginator.

### 3.17.2
* Add retrieval of IERS table to allow proper UT1-UTC calculation now leapseconds are going away (Fixes #674)
* Fix log message doubling and switch to ISO dateformat.
* Try archive request info retrieval a second time with the provisional name if we get no data back the first time

### 3.17.1
* Add MPC codes for the new ELP 0.35m Delta Rho telescopes in Aqawan B.
* Update MPC strings for telescope design and detector for the Delta Rho + QHY600 telescope + camera (Reported by @carrholt)
* Specify and allow minimum elevation for the JPL SBObs frontend, which eliminates the non-visible objects previously returned (The default min_elev specified in the JPL API docs doesn't seem to be actually applied)
* Fix `neox/tests/base.by` for removal of Numpy `long` which was breaking all the functional tests

### 3.17.0
* Long-term maintenance update to Rocky Linux 9 for the base Docker container image, Python 3.11 and Astropy 5.3.x.

### 3.16.4
* Add ability to return JSON versions of targets and ephemerides from the search and ephem endpoints for PTR support.

### 3.16.3
* Add ability to update NEOexchange with new targets from the JPL SBObs endpoint in ptr_neos() method.
* Add timeout and various failure modes catches for the JPL SBObs endpoint (Issue #661)

### 3.16.2
* Add CORS header support via `corsheaders` package and middleware

### 3.16.1
* Add command line management command to update a Body from find_orb elements (Issue #649)

### 3.16.0
* Add ability to query the JPL Small Body Observability API applying various filters (Issue #655)
* Add endpoint for PTR use to fetch visible NEOs for a given site and date returning either a templated table or JSON (Issue #654)

### 3.15.3
* Allow use of CN narrowband filters.

### 3.15.2
* Add suport for disabling SSL verification in data pulls for emergency use e.g. for the recent MPC website issues. (Issue #646)

### 3.15.1
* Bugfix for QHY support and objects leaving the CCD when using the central 30'x30' region and half-rate tracking. (Issue #644)

### 3.15.0
* Add QHY support as Issue [#630](https://github.com/LCOGT/neoexchange/issues/630)

### 3.14.3
* Fix issue for ignoring 'B'/CMOS observations from the MPC (Issue #640)
* Add short random delay of 2...5 secs to update_neocp_data
* Increase max length of proposal field to 55 characters.
* Merge feature/close_passes branch with routines for estimating NEO close approach frequency and a H vs frequency distribution from Farnocchia & Chodas, 2021, RNAAS, 5, 11.

### 3.14.2
* Add ability to filter Calibration Sources to only show spectrophotometric standards.

### 3.14.1
* Upgraded backend to Django 4.1, tweaks to the test suite to work better on other non-Linux platforms.

### 3.13.4
* Support for MuSCAT4 at FTS (E10)
* Fix trimming of trailing Z on datetime when recording Blocks if not present

### 3.13.3.1
* Add fix for changed link to file of observations when querying MPC body.

### 3.13.2
* Allow export of observations from  NEOexchange in LaTeX table or deluxetable format.
* Fix some inconsistencies in PDS exports (Issue #619).
* Filter out solar analogs that have quality<0 to allow them skipped when finding suitable ones for spectroscopy. (3.13.1.3)
* Switch default albedo to CNEOS standard 14%, fix guider gif movie axis labelling for earlier AstroPy versions also. (3.13.1.2)
* Add tests and traps for malformed dates in Goldstone targets CSV file. (Issue #617; 3.13.1.1)

### 3.13.1
* Major update for DART mission support to handle exporting of lightcurves (from NEOexchange or photometrypipeline) and FITS frames to the Planetary Data System (PDS)

### 3.12.5
* Fix issue with SuperBlocks for proposals with Time Critical time all being recorded as rapid_response.

### 3.12.4
* Fix for parsing physical parameters from the JPL SBDB API which are comma-separated rather than slash-separated. Allow for parsing of percentages as sigmas.

### 3.12.3
* Store the submitting observer in a new table linked to SuperBlock (Issue #608)

### 3.12.2
* Fix issue for 73P where visibility plots were plotting fragment 73P-BV instead (Issue #606)

### 3.12.1
* Add Gaia EDR3, DR3 and ATLAS-2 MPC catalog codes (Issue #603)
* Various fixes for pipeline processing. Increase depth of cross match catalog to r=16.5

### 3.12.0
* Add option to set fractional ephemeris rate.
* Set default observing mode to 50% object's rate for moving targets (except for comets and spectroscopy)
* Fix frame updating for change in archive header returns.

### 3.11.1
* Change threshold on 1/a0 for Dynamically New Comets from 1e-4 to 4e-5.

### 3.11.0
* Update Summary pages for enhanced usability and utility.
* Add body publication status.
* Add form for updating period from LC plot page.

### 3.10.3
* Minor bug fixes and error handling.

### 3.10.2
* Fix ADES header info for new telescopes and MuSCAT instrument (Issue #578)
* Fix gif movie creation permission issues (Issue #580)

### 3.10.1
* Fix orbit plots for cometary elements.

### 3.10.0
* Add support for DAMIT and advanced LC plotting features.

### 3.9.1
* Implement dithering capabilities

### 3.9.0
* Implement DataProducts refactor for ALCDEF, Gifs, and Floyds Traces

### 3.8.13
* Adds galactic plane into the visualization plots.

### 3.8.12
* Adds support for multi-target spectroscopy blocks.

### 3.8.11
* Adds support for the two 1-m telescopes at Tenerife (Issue #555)

### 3.8.10
* Updates gif movies to fix intermitent issues and sort by filter.
* Add error to spectra plots.

### 3.8.9
* Fix issue with an alternative reporting format for artificial satellites which broke the Previous NEOCP page parser.
* Fix rare issue where scheduling form would reset to previous day in cases where there was limited visibility.

### 3.8.8
* Fix issue in error reporting when submitting cadence with no valid requests.
* Allow a specific FTP URL file to be passed for the Yarkovsky fetcher and planner (for when the 'latest' symlink doesn't get updated)

### 3.8.7
* Add support for generating PDS XML labels.
* Add support for fetching Yarkovsky targets from JPL ftp site.

### 3.8.6
* Update spectroscopy analysis capabilities.
* Add new Body method to compute and return distances and use this for the LOOK targets page.

### 3.8.5
Paginate new gif movie page to speed up load times and prevent connection errors

### 3.8.4
* Add observed location to observation timeline.
* Fix bugs and add features for lightcurve extraction.

### 3.8.3
Add support for adding new LOOK project targets.

### 3.8.2
Fix for cadences crossing semester boundaries.

### 3.8.1
Update default exposure time estimate to be instrument agnostic.

### 3.8.0.2
Fix for occasional OSError on LDAC catalogs.

### 3.8.0.1
make Gif creation more robust.

### 3.8.0
Add postgres support.

### 3.7.0
Add MuSCAT3 support and Repeat Exposure for long blocks

### 3.6.2
* Add support for Mt John observatory (MPC site code 474) for ephemeris computation. (Issue #499)
* Add a Time Critical option for scheduling spectroscopy (Issue #500)
* Fix a rare case when position computation using `sla_planel()` fails (Issue #498)

### 3.6.1
Change the retrieval or creation of new Frame records to eliminate chance of creating duplicates.

### 3.6.0
Update to Django 3.1 (and CentOS 8 for the Docker build)

### 3.5.2
Various small backend fixes:
* Fix HORIZONS SPK lookup on some comets (Issue #480)
* Prevent objects inheriting old elements when refitting with `find_orb` fails
* Fix crazy time from perihelion when mean anomaly is extremely close to 0/360.0 (Issue #484)
* Catch various URL connection errors
* Update internal links to SMASS datasets if they change after ingestion (Issue #486)

### 3.5.1.4
Limit Solar Analog spectra to 1 regardless of frames requested for Target
Fix more Server Error Bugs

### 3.5.1.3
A couple bug fixes

### 3.5.1.2
Implement lc_plot fix to read in comet mags from Horizons.

### 3.5.1.1
Fix creation of hours-up plots (Due to a need to work around [astropy/numpy bug](https://github.com/astropy/astropy/issues/9374) with filtering on `datetime`s in AstroPy `Table`s with AstroPy >= 3.2.2)

### 3.5.1
* Allow editing of window for spectroscopic calibration targets.
* Fix for incorrect slot length calculation with multiple spectra exposures.
* Upgrades astropy minimum version to 3.2.3 for updated USNO Earth Orientation Parameter URLs and also the minimum version that works on python 3.8
* Adds storage of the orbit RMS from MPC DB
* LOOK Project updates:
  * Adds storage of reciprocal semi-major axis from MPC DB as a PhysicalParameter
  * Adds additional Body attribute to return reciprocal semi-major axis
  * Adds new get_cadence_info() method to summarize whether an object's cadence is underway or has halted and adds this into the LOOK Project template
* Allow search of static (sidereal) calibration sources.

### 3.5.0
Add Light curve analysis tools
* active plotting of light curves
* uploading and displaying annotated gifs for images
* automatic light curve extraction for all image sets
* uploading ALCDEF files to S3

### 3.4.1
Add Parallactic angle option for spectroscopic observations.

### 3.4.0
Update Photometry to use GAIA-DR2

### 3.3.2
Initial support for the LCO Outbursting Objects Key (LOOK) Project

### 3.3.0
* Send proper motion details for solar analogs through to the LCO observing system.
* Display the most recent time of ingest or update on the Body details page.
* Truncate observing windows by the object's visibility as well as the site's darkness times.
* Warn about scheduling of objects that would fail lunar distance constrains before submitting.
* Fix the light curve extraction code to work with comet names
* Refactor all the Django models into separate domain-specific files.

### 3.2.9
Add ability to cancel observations.

### 3.2.8
* Add 2x2 binning & central chip section mode suppport (for faster readout on speedy rocks).
* Fix table parsing of Arecibo targets.

### 3.2.7
* Allow ingestion of numbered comet and comet fragment observations.
* Fix various time out issues with prefetching.
* Update pagination format.
* Fix parsing of comets in Arecibo target lists.
* Add ability to query HORIZONS for comets which have multiple element sets/target bodies available.

### 3.2.6.1
Index frequently used model fields.

### 3.2.6
Fix broken spectra plot
Update Minimum Django Requirements

### 3.2.5
Fix a rare comet bug.

### 3.2.4
Fix a few rare bugs.

### 3.2.3
Allow Time Critical observations within the same proposal and allow selection of this from the scheduling form.

### 3.2.2
Add observation timeline.

### 3.2.0
Add models for physical parameters and Designations
*Includes specific model for colors
*Search includes any of a body's several designations
*Does not remove anything from the Body model

### 3.1.1
Convert Spectroscopy plots into Bokeh for added interactivity.

### 3.0.5
Fix lingering tests for the LCO Request V3 language change

### 3.0.4
Change to LCO Request V3 language

### 3.0.3
Add long-term planning plots showing how the sky position, helio/geocentric distance, magnitude, elongation, Moon-object separation and Moon phase, positional uncertainty and visibility and on-sky rate of motion change with time.

### 3.0.2
Minor bug fixes

### 3.0.1
Minor bug fixes

### 3.0.0
Support for deploying into Amazon Web Services (AWS) using Kubernetes and Helm

### 2.8.9
Add support for the ELP Dome B 1-meter telescope.

### 2.8.6
Change URL scheme for new prefix

### 2.8.5
Modifications to scheme on refitting elements.

### 2.8.4
Add support for displaying log Flux plots of spectrophotometric standards with CTIO/HST/Oke spectra. Add view to show best calibration sources for the telescopes for the current night.

### 2.8.3
* Enhance guide movie creation.
* Allow for graceful failure when outside web endpoints are down.

### 2.8.2
Add ADES PSV export and MPC1992 and ADES PSV download options.

### 2.8.1
Several small updates and fixes
* Improve tests for updated firefox
* Remove gaps between RADAR target ingest & orbit update
* Add error handling for spectroscopy when a 2m isn't available

### 2.8.0
Improve Static Source Scheduling
* Add features to Calib Scheduling Confirmation page to bring it up to date with standard version.
* Add warning for potentially saturated targets.
* Add Tests for Calib scheduling confirmation page
* Add Solar Analog details to NEO scheduling confirmation page
* Make exposure time calculator for Spectroscopic observations of Solar Analogs

### 2.7.13
Calculate frame midpoint based on UTSTOP rather than EXPTIME. Improve ingestion of new objects and record and output discovery asterisks.

### 2.7.12
Output of compute_ephem is now a dictionary.

### 2.7.11
Allow for automatic updating of targets.
* Update observations from MPC daily.
* Update orbits with FindOrb or from MPC daily.
* Be smarter about when and how FindOrb updates an orbit.
* Update taxonomy daily.
* Update external spectroscopy weekly.

### 2.7.10
Several bug fixes
* Allow Download for all Programs
* Allow for no visible ephemeris for very close objects
* Fix data pull from Arecibo page

### 2.7.9
Improve Cadence scheduling
* Default end-date is current date + 24 hours
* Adjust jitter/Period from the confirmation page
* Handle bad dates rather than crashing
* Various warnings and tips to help with scheduling

### 2.7.8
Comet elements are now selected based on nearest in time.

### 2.7.7
Several patches for tests and minor issue fixes

### 2.7.6
Add Generic Telescope Classes

### 2.7.5
Update the scheduling interface to allow for more options
* Display UT time on website
* Display Site/Telescope class on Confirmation page
* Display Visibility of requested target
* Allow for Exposure time Adjustment
* Display Moon info
* Adjust Max Airmass
* Adjust IPP
* Adjust Minimum Moon Distance
* Adjust Acceptability Threshold

### 2.7.4

Improve the cross-identification code for multiply desiginated objects and periodic comets.

### 2.7.3

Fix issues with interactions between FindOrb and candidates/comets
* Remove Perturbation Code


### 2.7.2

Spectroscopic Graphical tools
* Create and display a gif of the guidefreames during an observation
* Create and display a spectroscopic trace based on the reduced data

### 2.7.1

Add latitude, longitude, height for 0m4b at Tenerife (Z17). Update find_orb build procedure.

### 2.7.0

Flux Standards
* Add Static Source Model to hold flux, spectral, solar and RV standards.
* Add Calibrations List page.
* Add Calibration detail descriptions.
* Allow for sorting out and scheduling spectra for Solar analogs.

### 2.6.0

Calculate and forward more precise orbital elements for spectroscopic observations.

### 2.5.3

Update light curve extraction.
* Pull from Tracking Number rather than block number
* Capable of incorporating any number of blocks for a given target within a given time frame.
Add motion details to characterization page.

### 2.5.2

Robotic scheduler and low-level ToO support.

### 2.5.1
Add block record keeping for spectroscopy.

### 2.5.0
Create a characterization page for spectroscopy support
* Pull out targets of interest.
* Check of previous spectroscopy from SMASS and MANOS.
* Calculate observing window for the next 3 months for each target.

### 2.4.1

* Change default binning for 0.4m's to bin 1x1.
* Change default proposals for 2018B semester.
* Switch from OpBeat to Rollbar.

### 2.4.0

Add basic spectroscopy support to NEOexchange:
* Added a SNR estimator which can transform the predicted V mag to a variety of different magnitudes for several different taxonomic types (SDSS-i and a Mean taxonomic class is assumed right now) and include the effects of the Moon and zodiacal light. The SNR estimator includes a generalized telescope and instrument model which can be adapted to other telescopes/instruments in the future.
* Added ability to submit spectroscopic observations and associated calibrations to the LCO Network.

### 2.3.6

Bite the Bullet and Update to Python 3.6

### 2.2.0

Added capability of requesting multiple filters when making a user request.

### 2.1.6

Reduce connection maximum age to 60 seconds. Switch off perturbations in ephemeris computation calls.

### 2.1.5

Update Selenium to 3.11 and Django to 1.11. Refactor functional tests for Valhalla/JavaScript-based authentication. Add functionality to ingest targets from text file list of target names.

### 2.1.4

Better separate Block Registration from SuperBlock Registation so that Blocks only see frames taken during that individual Block and Block times are separate from SuperBlock Start and End times.

### 2.1.3

Add support and new object type for hyperbolic asteroids such as A/2017 U7 and A/2018 C2. Increase ephemeris spacing to 15 mins prevent timeouts.

### 2.1.2

Add support for the 0.4m telescopes at Cerro Tololo, Sutherland and McDonald.

### 2.1.1

Fix for missing absolute magnitudes breaking the diameter calculation.

### 2.1.0

Fixes for non-cadence submitting. Improved error message passthrough from scheduling endpoints. Fixes for block reporting. First part of spectroscopy support for storing spectral taxonomies.

### 1.9.0

Add cadence support.

### 1.8.3

Add check for and marking of 'was not a minor planet' in the Previous NEOCP page
as spacecraft.
Fixes for POND submitted blocks and lightcurve extraction.
Changes for the new semester boundaries.

### 1.8.2

Bug fix for zooming Analyser view. Feature update on making markers for candidates clickable.

### 1.8.1

New MPC site codes for the second 0.4m telescopes at Tenerife and Maui.

### 1.8.0

- Adding ability to push candidates to Agent NEO on the Zooniverse platform
- Change ReqDB observation submission to Valhalla API submission

### 1.7.2

New MPC site code (Q58) for the 0.4m telescope at Siding Spring. Use case-sensitive searches for updating NEOCP Bodies.

### 1.7.1

Bug fixes in zeropoint determination for newer versions of astroquery. Deploy mtdlink into the container.

### 1.7.0

Astrometry in the browser

### 1.6.9

Change overheads for Sinisto observations. Handle scheduling problems at semester changover at CPT.

### 1.6.8

Cleanups for leaner docker containers.

### 1.6.7.1

Lower the default IPP values. Round arc and not-seen values on the home page.

### 1.6.7

Trap the submission of objects that have no visibility windows.

### 1.6.6

Fix for incorrect revisions being created and clean up script

### 1.6.5

Add fix and trap for a site which has no working telescopes.

### 1.6.4

Addition of 0.4m telescope support.

### 1.6.0-1.6.3

Internal version numbers during addition of 0.4m telescope support.

### 1.5.5

Switch over telescope at Cerro Tololo (W85) to Sinistro. Increase the InterProposal Priority (IPP) value for requests at McDonald (V37). Switch imports to newer pySLALIB module.

### 1.5.4

Update for LCO rebranding.

### 1.5.3

Switch over 2 telescopes at South Africa (K91 & K92) to Sinistro. Filter out proposals with <10 blocks from the block efficiency plot.

### 1.5.2

### 1.5.1

Correct a long-running problem where we didn't correct the Frame midpoint for
half of the exposure time for our own frames. Store FWHM in the Frame objects
when creating.

### 1.5.0

Django 1.10 release

### 1.4.6
Prevent creation of Bodies without orbital elements. Add 0.4m site codes for
proper attribution when creating frames. Fix missing `.fits` extensions in archive
replies when creating Frames.

### 1.4.5
Fix for Arecibo object parsing.

### 1.4.4
Adding short delay when polling MPC for object info.

### 1.4.3
Adding support for new Sinistro (K93) camera at CPT

### 1.4.2
Better comet handling

### 1.4.1
Better support for new request and frame APIs

### 1.4.0
- Adding support for new request and frame APIs

### 1.3.0
- Restructuring frame parsing out of `views.py`

### 1.2.5alpha
- Moon phase on homepage
