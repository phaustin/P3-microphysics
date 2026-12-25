# Predicted Particle Properties (P3) Microphysics Parameterization

This repository contains the  P3 microphysics scheme and associated components. The package includes the main P3 Fortran module and the lookup tables, all of which are necessary to run with P3 in any model.  It also contains the code necessary to generate the lookup tables, a simple 1D kinematic model (interfaced with P3), and other various things.

## Details on respository contents:

### ./src
This directory contains the main P3 module and the codes necessary to geneate the lookup tables, which are pre-computed and accessed during run-time.  The instructions for generating the lookup tables are found in comment blocks in the code.
- create_p3_lookupTable_1.f90
- create_p3_lookupTable_2.f90
- microphy_p3.f90

### ./interfaces
This subdirectory contains code for interefaces with the GEM and CM1 models, for specific model versions, that have been modified to include necessary changes for latest P3 code.  All code related to the interface of the WRF model can be found in the GitHub respository for WRF.
- ./interfaces/gem
- ./interfaces/cm1

### ./kin1d
This subdirectory contains a simple kinematic 1D driving model to perform unit testing of P3.  The README file in that subdirectory describes how to set up and run the model.  A Python plotting script to generate time-height plots from the output is provided.
- Makefile
- README
- ./src
- ./levels
- ./lookup_tables
- ./plots
- ./soundings

### ./lookup_tables
This directory contains the lookup tables (text files), generated from the codes in ./code_p3, necessary to run P3.  During integration, they are read once at the beginning of the time step by s/r P3_INIT and stored in memory.  There are two versions of the main lookup table (1), one for 2-moment-ice and one for 3-moment-ice, and one version of lookup table 2.  Note, the version numbers of the tables are for the tables themselves, and are different than the version number of P3.
- p3_lookupTable_1.dat-v[LATEST VERSION]_2momI
- p3_lookupTable_1.dat-v[LATEST VERSION]_2momI
- p3_lookupTable_2.dat-v[LATEST VERSION]

### ./p3_microphysics
Meson build of the kinematic driver, and the test that checks its output. See "Building with meson" below.

### ./recipe
Conda recipe for two packages: `p3-microphysics` (`execld` and the lookup tables) and `p3-microphysics-python` (the `p3_microphysics` Python module, which uses the tables of the first). The Python versions to build for are in `variants.yaml`. The Python module is not built on Windows yet.

### ./publications
This subdirectory contains PDF versions of the published scientific artiticles that describe the major developments of the P3 scheme.

### Building with meson
The meson build produces the same `execld` as `kin1d/Makefile`, with the same compiler flags. With [pixi](https://pixi.sh) installed, on macOS (arm64) or Windows:

    pixi run test       # build, then check all four configurations
    pixi run package    # build and test the conda packages, in ./output

On macOS the output must be byte-identical to the Makefile build. On other platforms the differences must be no larger than those caused by compiling with `-O2` on macOS; `p3_microphysics/tests/check_kin1d.py` explains the test and how to regenerate the reference output.

To upload a package:

    pixi exec -s anaconda-client anaconda upload -u eoas_ubc output/<platform>/<package>.conda

### Calling the kinematic driver from Python
`p3_microphysics/p3_kin1d.f90` holds the steps of `kin1d/src/cld1d.f90` as separate subroutines, wrapped with f2py. To build and install the `p3_microphysics` Python package in the pixi environment:

    pixi run install        # after any change to the Fortran, run this again
    pixi run test-python    # install, then check all four configurations

`kin1d/plots/plot_kin1d_f2py_notebook.md` runs the driver this way and plots the result. The comments in `p3_kin1d.f90` describe the arguments, and `print(p3_microphysics.advect.__doc__)` shows a Python signature. Installed this way, the package has its own copy of the lookup tables, sounding and levels; the conda package uses those of `p3-microphysics`. `p3_microphysics.data_dir()` finds either one; `P3_DATA_DIR` takes precedence if it is set.

- P3 can be initialized only once in a process. To change the configuration, restart Python.
- Do not import the package from the root of this repository, where Python finds the source folder of the same name instead.

### Running the packaged driver
`execld` reads `p3_config.txt` from the working directory and writes `out_p3.dat` there. It finds its lookup tables, sounding and levels under `P3_DATA_DIR`, which activating the conda environment sets. If `P3_DATA_DIR` is not set, it looks in the working directory.

    cp $P3_DATA_DIR/p3_config.txt .
    execld

### Playlist
The following are links to the primary P3 theme songs.
- "Livin la vida loca", Ricky Martin: https://www.youtube.com/watch?v=ltRgb4SJ1uk
- "First we take Manhattan", Leonard Cohen: https://www.youtube.com/watch?v=5rhM1i43NK8

### Further details of the P3 scheme and this repository will be added in the near future.

![P3 mascot](https://user-images.githubusercontent.com/69904757/181296805-14d4de0c-319e-4a28-8a06-5df6d6ac1725.png)
