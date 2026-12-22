fc = meson.get_compiler('fortran')

# The flags of kin1d/Makefile. -O0 is the Makefile's implicit default, stated
# here so that it also overrides any -O level set by meson-python or FFLAGS.
fortran_args = ['-cpp', '-DTIMING_P3', '-g', '-O0']
if fc.get_id() == 'gcc'
  fortran_args += ['-fbounds-check']
endif

execld = executable('execld',
  fortran_sources,
  fortran_args: fortran_args,
  install: true,
)

# A directory laid out as execld expects to find it under P3_DATA_DIR
data_dir = custom_target('p3-microphysics',
  input: [example_config, sounding, levels, lookup_tables],
  output: 'p3-microphysics',
  command: [py, files('prepare_data.py'), '@OUTPUT@', '@INPUT@'],
  build_by_default: true,
  install: true,
  install_dir: get_option('datadir'),
)

subdir('tests')
