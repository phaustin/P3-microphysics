fc = meson.get_compiler('fortran')

# -Dchecked=true gives the flags of kin1d/Makefile, whose implicit default is -O0. The
# -O level is always stated, to override any set by meson-python or FFLAGS.
common_fortran_args = ['-cpp', '-g']
if get_option('checked')
  common_fortran_args += '-O0'
  if fc.get_id() == 'gcc'
    common_fortran_args += '-fbounds-check'
  endif
else
  common_fortran_args += '-O2'
endif
fortran_args = common_fortran_args + ['-DTIMING_P3']

if get_option('driver')
  execld = executable('execld',
    fortran_sources,
    fortran_args: fortran_args,
    install: true,
  )

  # Only used during the build. The same flags as execld, so that the tables it
  # calculates are the ones execld would calculate.
  save_tables = executable('p3_save_tables',
    save_tables_sources,
    fortran_args: fortran_args,
  )
endif

# The Python package keeps its copy next to its modules, where data_dir() in
# __init__.py looks for it
if get_option('python_ext')
  data_install_dir = py.get_install_dir(pure: false) / 'p3_microphysics'
else
  data_install_dir = get_option('datadir')
endif

# A directory laid out as execld expects to find it under P3_DATA_DIR
if get_option('driver')
  data_dir = custom_target('p3-microphysics',
    input: [example_config, sounding, levels, lookup_tables],
    output: 'p3-microphysics',
    command: [py, files('prepare_data.py'), save_tables, '@OUTPUT@', '@INPUT@'],
    build_by_default: true,
    install: true,
    install_dir: data_install_dir,
  )

  subdir('tests')
endif

# The Python package, built by pip (see pyproject.toml) but not by default
if get_option('python_ext')
  add_languages('c', native: false)

  py.install_sources('__init__.py', pure: false, subdir: 'p3_microphysics')

  incdir_numpy = run_command(py, ['-c', 'import numpy; print(numpy.get_include())'],
    check: true).stdout().strip()
  incdir_f2py = run_command(py, ['-c', 'import numpy.f2py; print(numpy.f2py.get_include())'],
    check: true).stdout().strip()

  f2py_wrapper = custom_target('_p3_kin1dmodule.c',
    input: 'p3_kin1d.f90',
    output: '_p3_kin1dmodule.c',
    command: [py, '-m', 'numpy.f2py', '@INPUT@', '-m', '_p3_kin1d', '--lower',
              '--build-dir', '@OUTDIR@', 'skip:', 'p3_configuration', ':'],
  )

  # On Windows, link the GCC runtime statically: its DLLs may not be found at import.
  # Other compilers do not have these options, and gcc ignores -static-libgfortran, so
  # gfortran has to do the linking.
  ext_link_args = []
  ext_kwargs = {}
  if host_machine.system() == 'windows' and fc.get_id() == 'gcc'
    ext_link_args += ['-static-libgfortran', '-static-libquadmath', '-static-libgcc']
    ext_kwargs += {'link_language': 'fortran'}
  endif

  # Otherwise the C compiler links. Do not say so with link_language: 'c', because meson
  # then leaves out libgfortran, and the module cannot be imported. Meson does not give
  # the C compiler flang's runtime.
  # On Windows, flang's object files name the runtime library themselves.
  ext_dependencies = [py.dependency()]
  if fc.get_id() == 'llvm-flang' and host_machine.system() != 'windows'
    ext_dependencies += fc.find_library('flang_rt.runtime')
  endif

  py.extension_module('_p3_kin1d',
    python_ext_sources, 'p3_kin1d.f90', f2py_wrapper, incdir_f2py / 'fortranobject.c',
    # Not include_directories(), which refuses paths inside the source tree, where pixi
    # keeps its environment
    c_args: ['-I' + incdir_numpy, '-I' + incdir_f2py],
    dependencies: ext_dependencies,
    # The flags of execld, without the timers, whose results are not returned
    fortran_args: common_fortran_args,
    link_args: ext_link_args,
    install: true,
    subdir: 'p3_microphysics',
    kwargs: ext_kwargs,
  )
endif
