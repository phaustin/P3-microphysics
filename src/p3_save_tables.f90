program p3_save_tables
  ! Write binary copies of the P3 lookup tables next to the text ones, for p3_init to
  ! read instead. See "binary copies of the lookup tables" in microphy_p3.f90.
  !
  !     p3_save_tables DIR 2mom|3mom
  !
  ! P3 can be initialized only once in a process, so run it once for each kind of ice.
  ! Delete older binary files first: p3_init would read them here too.
  use microphy_p3, only: p3_init, p3_write_binary_tables, STATUS_OK
  implicit none
  character(len=1024) :: dir
  character(len=8)    :: moments
  integer             :: stat

  if (command_argument_count() /= 2) error stop 'usage: p3_save_tables DIR 2mom|3mom'
  call get_command_argument(1, dir)
  call get_command_argument(2, moments)
  if (moments /= '2mom' .and. moments /= '3mom') error stop 'the second argument must be 2mom or 3mom'

  ! Two categories with liquid fraction, so that all of table 2 is read
  stat = STATUS_OK - 1
  call p3_init(dir, 2, moments == '3mom', .true., 'KIN1D', stat, .false., .false.)
  if (stat /= STATUS_OK) error stop 'P3_INIT failed'
  call p3_write_binary_tables(dir, moments == '3mom', stat)
  if (stat /= STATUS_OK) error stop 'could not write the binary tables'
end program p3_save_tables
