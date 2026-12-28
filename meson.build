project('p3_microphysics',
  version: '5.5.2',
  meson_version: '>=1.3.0',
  default_options: ['buildtype=plain'],
)

add_languages('fortran', native: false)

py = import('python').find_installation(pure: false)

# Compiled where they are, so that merging upstream P3 stays simple. Do not use
# the kin1d/src/microphy_p3.f90 symlink: git on Windows may not create it.
fortran_sources = files(
  'src/microphy_p3.f90',
  'kin1d/src/routinesCld1d.f90',
  'kin1d/src/cld1d.f90',
  'kin1d/src/execld.f90',
)

# Writes binary copies of the lookup tables, which P3 reads much faster than the text
save_tables_sources = files('src/microphy_p3.f90', 'src/p3_save_tables.f90')

# What the Python extension needs besides p3_microphysics/p3_kin1d.f90
python_ext_sources = files(
  'src/microphy_p3.f90',
  'kin1d/src/routinesCld1d.f90',
)

lookup_tables = files(
  'lookup_tables/p3_lookupTable_1.dat-v6.9-2momI.gz',
  'lookup_tables/p3_lookupTable_1.dat-v6.9-3momI.gz',
  'lookup_tables/p3_lookupTable_2.dat-v6.2.gz',
  'lookup_tables/p3_lookupTable_3.dat-v1.4.gz',
)
sounding = files('kin1d/soundings/snd_input.KOUN_00z1june2008.data')
levels = files('kin1d/levels/levs_41.dat')
example_config = files('kin1d/src/p3_config.txt')

subdir('p3_microphysics')
