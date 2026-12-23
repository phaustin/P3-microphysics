!!!!!!!!
!
!  The kinematic driver of kin1d/src/cld1d.f90 (Jason Milbrandt), split into
!  subroutines to be wrapped by f2py and called from Python.
!
!  As in climlab_betts_miller.f90 of climlab-sbm-convection:
!  - no module, just a collection of subroutines
!  - no i/o, except that P3_INIT reads the lookup tables and prints its progress
!  - driver parameters are passed as explicit inputs, not compiled in
!  - explicit array dimensions for all input and output variables
!  - grid dimensions are input variables (f2py works them out from the arrays)
!
!  The time loop belongs to the caller. In the order cld1d.f90 does it:
!
!     init_p3, sounding_profiles          once
!     updraft                             vertical velocity at the end of the step
!     advect                              advection, compressibility, divergence, cooling
!     microphysics                        P3
!     limit_drying                        keeps moisture at low levels
!
!  cld1d.f90 keeps the values of the previous step in separate arrays ([x]_m).
!  These always equal the state at the start of the step, so here they are just
!  the values the caller had before calling advect.
!
!  Profiles run from the top of the column (k=1) to the ground (k=nk), and are
!  single precision. "stat" is 0 on success. When it is not, the subroutine has
!  done nothing: these are cases where the original code would execute STOP, which
!  would end the Python process.
!
!  Arguments marked intent(in,out,copy) are inputs that are returned updated; the
!  caller's arrays are not changed.
!
!!!!!!!!!!!!

subroutine init_p3(lookup_dir, ncat, trplmomice, liqfrac, stat)
  ! Read the lookup tables. P3 can be initialized only once in a process, so use
  ! a new process (or restart the kernel) to change the configuration.
  !
  !  input:   lookup_dir   directory of the unzipped lookup tables
  !           ncat         number of ice categories
  !           trplmomice   triple-moment (true) or double-moment (false) ice
  !           liqfrac      predict the liquid fraction of ice
  !  output:  stat         1: a lookup table is missing
  !                        2: already initialized with another configuration
  !                        3: P3_INIT reported an error
  !                        4: ncat is less than 1
  use microphy_p3, only: p3_init
  implicit none
  character(len=*), intent(in)  :: lookup_dir
  integer,          intent(in)  :: ncat
  logical,          intent(in)  :: trplmomice, liqfrac
  integer,          intent(out) :: stat
  logical :: known, same, found, found3

  stat = 4
  if (ncat < 1) return

  call p3_configuration(ncat, trplmomice, liqfrac, .false., known, same)
  if (known) then
     stat = merge(0, 2, same)
     return
  endif

  ! P3_INIT stops if it cannot open a table. These versions must be those that
  ! P3_INIT has in version_intended_table_[x].
  if (trplmomice) then
     inquire(file=trim(lookup_dir)//'/p3_lookupTable_1.dat-v6.9-3momI', exist=found)
     inquire(file=trim(lookup_dir)//'/p3_lookupTable_3.dat-v1.4', exist=found3)
     found = found .and. found3
  else
     inquire(file=trim(lookup_dir)//'/p3_lookupTable_1.dat-v6.9-2momI', exist=found)
  endif
  if (found .and. ncat > 1) inquire(file=trim(lookup_dir)//'/p3_lookupTable_2.dat-v6.2', exist=found)
  stat = 1
  if (.not. found) return

  stat = 3   ! P3_INIT does not set stat when it finds a wrong table version
  call p3_init(lookup_dir, ncat, trplmomice, liqfrac, 'KIN1D', stat, .false., .false.)
  if (stat /= 0) then
     stat = 3
     return
  endif
  call p3_configuration(ncat, trplmomice, liqfrac, .true., known, same)
end subroutine init_p3


subroutine p3_configuration(ncat, trplmomice, liqfrac, set, known, same)
  ! Remember the configuration P3 was initialized with, or compare with it.
  ! Not wrapped for Python.
  implicit none
  integer, intent(in)  :: ncat
  logical, intent(in)  :: trplmomice, liqfrac, set
  logical, intent(out) :: known, same
  integer, save :: ncat0 = 0
  logical, save :: trplmomice0 = .false., liqfrac0 = .false.

  if (set) then
     ncat0 = ncat
     trplmomice0 = trplmomice
     liqfrac0 = liqfrac
  endif
  known = ncat0 > 0
  same = known .and. ncat == ncat0 .and. (trplmomice .eqv. trplmomice0)  &
               .and. (liqfrac .eqv. liqfrac0)
end subroutine p3_configuration


subroutine saturation_mixing_ratio(t, p, qsat)
  ! Saturation with respect to liquid above the triple point and ice below it
  ! (Tetens; the FOEW and FOQST statement functions of cld1d.f90).
  !
  !  input:   t      temperature [K]
  !           p      pressure [Pa]
  !  output:  qsat   [kg kg-1]
  implicit none
  real, intent(in)  :: t, p
  real, intent(out) :: qsat
  real, parameter   :: trpl = .27316e+3          ! triple point of water [K]
  real, parameter   :: eps1 = .62194800221014    ! rgasd/rgasv
  real, parameter   :: eps2 = .3780199778986     ! 1 - eps1
  double precision  :: foew

  foew = 610.78d0*dexp( dmin1(dsign(17.269d0,dble(t)-dble(trpl)),              &
                              dsign(21.875d0,dble(t)-dble(trpl)))              &
                        *dabs(dble(t)-dble(trpl))                              &
                        /(dble(t)-35.86d0+dmax1(0.d0,dsign(28.2d0,dble(trpl)-dble(t)))))
  qsat = dble(eps1)/(dmax1(1.d0,dble(p)/foew)-dble(eps2))
end subroutine saturation_mixing_ratio


subroutine sounding_profiles(z, z_snd, p_snd, t_snd, td_snd, rdgas, nk, nsnd,  &
                             p, t, qv, rho, dz, stat)
  ! Interpolate a sounding to the model levels.
  !
  !  input:   z        height of the model levels, top first [m]
  !           z_snd    height of the sounding levels, lowest first [m]
  !           p_snd    pressure [Pa]
  !           t_snd    temperature [K]
  !           td_snd   dew point [K]
  !           rdgas    gas constant of dry air [J kg-1 K-1]
  !  output:  p, t     pressure [Pa] and temperature [K]
  !           qv       water vapor mixing ratio [kg kg-1]
  !           rho      air density [kg m-3]
  !           dz       layer thickness that P3 uses for sedimentation [m]
  !           stat     1: heights are not in the order above, or there are fewer
  !                       than 2 model levels, or not 4 to 300 sounding levels
  use subs_cld1d, only: vertint2b
  implicit none
  integer, intent(in)  :: nk, nsnd
  real,    intent(in)  :: z(nk), z_snd(nsnd), p_snd(nsnd), t_snd(nsnd), td_snd(nsnd)
  real,    intent(in)  :: rdgas
  real,    intent(out) :: p(nk), t(nk), qv(nk), rho(nk), dz(nk)
  integer, intent(out) :: stat
  real    :: td
  integer :: k
!f2py depend(nk) p,t,qv,rho,dz
!f2py depend(nsnd) p_snd,t_snd,td_snd

  p = 0.
  t = 0.
  qv = 0.
  rho = 0.
  dz = 0.
  stat = 1
  if (nk < 2 .or. nsnd < 4 .or. nsnd > 300) return   ! 300 is a limit of vertint2b
  if (.not. all(z(1:nk-1) > z(2:nk))) return
  if (.not. all(z_snd(1:nsnd-1) < z_snd(2:nsnd))) return
  stat = 0

  do k = 1,nk
     call vertint2b(p(k), z(k), p_snd,  z_snd, nk, nsnd)
     call vertint2b(t(k), z(k), t_snd,  z_snd, nk, nsnd)
     call vertint2b(td,   z(k), td_snd, z_snd, nk, nsnd)
     rho(k) = p(k)/(rdgas*t(k))
     call saturation_mixing_ratio(td, p(k), qv(k))
  enddo

  do k = 2,nk
     dz(k) = z(k-1) - z(k)
  enddo
  dz(1) = dz(2)
end subroutine sounding_profiles


subroutine updraft(tsec, dt, z, rho, ampa, ampb, t_end, h, htop0, tscale1, tscale2,  &
                   nk, w, div, comp, stat)
  ! The evolving updraft: a half sine wave from the ground to a moving cloud top.
  !
  !  input:   tsec      time [s]
  !           dt        time step [s]
  !           z         height, top first [m]
  !           rho       air density [kg m-3]
  !           ampa      initial peak updraft [m s-1]
  !           ampb      maximum peak updraft [m s-1]
  !           t_end     time after which there is no updraft [s]
  !           h         maximum height of the cloud top [m]
  !           htop0     initial height of the cloud top [m]
  !           tscale1   period of the updraft strength [s]
  !           tscale2   period of the cloud top height [s]
  !  output:  w         vertical velocity [m s-1]
  !           div       divergence term [s-1]
  !           comp      compressibility term [s-1]
  !           stat      1: the Courant number is above 5, where NewWprof2 stops
  use subs_cld1d, only: newwprof2
  implicit none
  integer, intent(in)  :: nk
  real,    intent(in)  :: tsec, dt, z(nk), rho(nk)
  real,    intent(in)  :: ampa, ampb, t_end, h, htop0, tscale1, tscale2
  real,    intent(out) :: w(nk), div(nk), comp(nk)
  integer, intent(out) :: stat
  real, parameter :: pi = .314159265359e+1
  real :: wmax, htop, w2d(1,nk)
!f2py depend(nk) rho,w,div,comp

  wmax = ampa + (ampb-ampa)*0.5*(cos((tsec/tscale1)*2.*pi+pi)+1.)
  if (tsec > t_end) wmax = 0.
  htop = htop0 + (h-htop0)*0.5*(cos((tsec/tscale2)*2.*pi+pi)+1.)

  w = 0.
  div = 0.
  comp = 0.
  stat = 1
  if (.not. wmax*dt/(htop/nk) <= 5.) return
  stat = 0
  call newwprof2(w2d, w, wmax, htop, div, comp, rho, dt, z, nk)
end subroutine updraft


subroutine advect(w, div, comp, dt, h, grav, cp_air, t, qv, qc, nc, qr, nr,    &
                  qitot, qirim, qiliq, nitot, birim, zitot, nk, ncat, stat)
  ! One time step of everything but the microphysics: upwind advection,
  ! compressibility and divergence of all fields, and cooling by ascent.
  !
  !  input:   w, div, comp   from updraft
  !           dt             time step [s]
  !           h              depth of the domain; the advection takes the grid
  !                          spacing to be h/(nk-1) everywhere [m]
  !           grav, cp_air   gravity [m s-2], heat capacity [J kg-1 K-1]
  !  updated: t              temperature [K]
  !           qv, qc, qr     vapor, cloud and rain mass [kg kg-1]
  !           nc, nr         cloud and rain number [kg-1]
  !           qitot, qirim, qiliq   ice mass: total, rime, liquid [kg kg-1]
  !           nitot          ice number [kg-1]
  !           birim          rime volume [m3 kg-1]
  !           zitot          ice sixth moment, as P3 has it advected: sqrt(Z*N)
  !  output:  stat           1: the Courant number is above 1, where advec stops
  implicit none
  integer, intent(in)  :: nk, ncat
  real,    intent(in)  :: w(nk), div(nk), comp(nk), dt, h, grav, cp_air
  real                 :: t(nk), qv(nk), qc(nk), nc(nk), qr(nk), nr(nk)
  real, dimension(nk,ncat) :: qitot, qirim, qiliq, nitot, birim, zitot
  integer, intent(out) :: stat
  integer :: k, iice
!  These are not comments! Necessary directives to f2py
!f2py intent(in,out,copy) t,qv,qc,nc,qr,nr,qitot,qirim,qiliq,nitot,birim,zitot
!f2py depend(nk) div,comp,t,qv,qc,nc,qr,nr
!f2py depend(nk,ncat) qirim,qiliq,nitot,birim,zitot

  stat = 1
  if (nk < 2) return
  if (.not. all(w(1:nk-1)*dt/(h/(nk-1)) <= 1.)) return
  stat = 0

  call advect_field(t, .false.)
  do k = 1,nk
     t(k) = t(k) + dt*(-grav/cp_air*w(k))
  enddo
  call advect_field(qv, .true.)
  call advect_field(qc, .true.)
  call advect_field(nc, .true.)
  call advect_field(qr, .true.)
  call advect_field(nr, .true.)
  do iice = 1,ncat
     call advect_field(qitot(:,iice), .true.)
     call advect_field(qirim(:,iice), .true.)
     call advect_field(qiliq(:,iice), .true.)
     call advect_field(nitot(:,iice), .true.)
     call advect_field(birim(:,iice), .true.)
     call advect_field(zitot(:,iice), .true.)
  enddo

contains

  subroutine advect_field(x, tracer)
    use subs_cld1d, only: advec
    real,    intent(inout) :: x(nk)
    logical, intent(in)    :: tracer   ! add div and comp terms, and keep x >= 0
    real    :: x_m(nk)
    integer :: k

    x_m = x
    ! advec uses its cloud top arguments (h, nk here) only for the
    ! semi-Lagrangian option, which is switched off in the source
    call advec(x, w, h, 0., h, nk, nk, dt)
    if (tracer) then
       do k = 1,nk
          x(k) = amax1(0., x(k)-x_m(k)*(div(k)+comp(k))*dt)
       enddo
    endif
  end subroutine advect_field

end subroutine advect


subroutine microphysics(step, dt, w, p, dz, trplmomice, liqfrac, t_old, qv_old,  &
                        t, qv, qc, nc, qr, nr, qitot, qirim, qiliq, nitot,       &
                        birim, zitot, nk, ncat, prt_liq, prt_sol, diag_ze,       &
                        diag_effc, diag_effi, diag_vmi, diag_di, diag_rhoi, stat)
  ! One time step of P3, with the options that cld1d.f90 uses.
  !
  !  input:   step              time step number, from 1
  !           dt                time step [s]
  !           w, p, dz          vertical velocity [m s-1], pressure [Pa], layer
  !                             thickness [m]
  !           trplmomice, liqfrac   as passed to init_p3
  !           t_old, qv_old     t and qv at the start of the step, before advect
  !  updated: t ... zitot       as in advect
  !  output:  prt_liq, prt_sol  liquid and solid precipitation rate [m s-1]
  !           diag_ze           reflectivity, -99 where there is no echo [dBZ]
  !           diag_effc         effective radius of cloud [m]
  !           diag_effi         effective radius of ice [m]
  !           diag_vmi          mass-weighted fall speed of ice [m s-1]
  !           diag_di           mean diameter of ice [m]
  !           diag_rhoi         bulk density of ice [kg m-3]
  !           stat              1: init_p3 has not been called with this
  !                                configuration
  use microphy_p3, only: p3_main, n_qitype
  implicit none
  integer, intent(in)  :: step, nk, ncat
  real,    intent(in)  :: dt, w(nk), p(nk), dz(nk), t_old(nk), qv_old(nk)
  logical, intent(in)  :: trplmomice, liqfrac
  real                 :: t(nk), qv(nk), qc(nk), nc(nk), qr(nk), nr(nk)
  real, dimension(nk,ncat) :: qitot, qirim, qiliq, nitot, birim, zitot
  real,    intent(out) :: prt_liq, prt_sol, diag_ze(nk), diag_effc(nk)
  real,    intent(out) :: diag_effi(nk,ncat), diag_vmi(nk,ncat)
  real,    intent(out) :: diag_di(nk,ncat), diag_rhoi(nk,ncat)
  integer, intent(out) :: stat
!f2py intent(in,out,copy) t,qv,qc,nc,qr,nr,qitot,qirim,qiliq,nitot,birim,zitot
!f2py depend(nk) p,dz,t_old,qv_old,t,qv,qc,nc,qr,nr,diag_ze,diag_effc
!f2py depend(nk,ncat) qirim,qiliq,nitot,birim,zitot,diag_effi,diag_vmi,diag_di,diag_rhoi

  integer, parameter :: ni = 1, n_diag_2d = 1, n_diag_3d = 1
  logical :: known, same
  real, dimension(ni)    :: liq, sol, drzl, rain, crys, snow, grpl, pell, hail, sndp, wsnow
  real, dimension(ni,nk) :: th_old, th, qv_m, ssat, cldfrac
  real :: diag_2d(ni,n_diag_2d), diag_3d(ni,nk,n_diag_3d)
  real :: qi_type(ni,nk,n_qitype), diag_dhmax(ni,nk,ncat)

  prt_liq = 0.
  prt_sol = 0.
  diag_ze = -99.
  diag_effc = 0.
  diag_effi = 0.
  diag_vmi = 0.
  diag_di = 0.
  diag_rhoi = 0.
  call p3_configuration(ncat, trplmomice, liqfrac, .false., known, same)
  stat = 1
  if (.not. same) return
  stat = 0

  ! the driver's exponent, not the rd/cp that P3 uses inside
  th_old(1,:) = t_old*(1.e+5/p)**0.286
  th(1,:)     = t*(1.e+5/p)**0.286
  qv_m(1,:)   = qv_old
  ssat = 0.   ! P3 diagnoses this itself

  if (.not. trplmomice) zitot = 0.
  if (.not. liqfrac)    qiliq = 0.

  ! The column arrays are passed as P3's (its:ite,kts:kte) slabs with ite = its
  call p3_main(qc, nc, qr, nr, th_old, th, qv_m, qv, dt, qitot, qirim, qiliq, nitot,   &
               birim, zitot, ssat, w, p, dz, step, liq, sol, 1, ni, 1, nk, ncat,       &
               diag_ze, diag_effc, diag_effi, diag_vmi, diag_di, diag_rhoi,            &
               n_diag_2d, diag_2d, n_diag_3d, diag_3d,                                 &
               .true.,                  & ! log_predictNc
               'KIN1D',                 &
               1.0, 1.0,                & ! calibration factors, deposition and sublimation
               .false.,                 & ! debug_on
               .false., 1., 1., cldfrac, & ! no cloud fraction parameterization
               trplmomice, liqfrac,                                                    &
               prt_drzl=drzl, prt_rain=rain, prt_crys=crys, prt_snow=snow,             &
               prt_grpl=grpl, prt_pell=pell, prt_hail=hail, prt_sndp=sndp,             &
               prt_wsnow=wsnow, qi_type=qi_type, diag_dhmax=diag_dhmax)

  t = th(1,:)*(p*1.e-5)**0.286
  prt_liq = liq(1)
  prt_sol = sol(1)
end subroutine microphysics


subroutine limit_drying(z, qv_init, z_max, fraction, qv, nk)
  ! Keep low-level moisture from being used up.
  !
  !  input:   z          height [m]
  !           qv_init    initial vapor mixing ratio [kg kg-1]
  !           z_max      height below which to do this [m]
  !           fraction   smallest fraction of qv_init allowed
  !  updated: qv         vapor mixing ratio [kg kg-1]
  implicit none
  integer, intent(in) :: nk
  real,    intent(in) :: z(nk), qv_init(nk), z_max, fraction
  real                :: qv(nk)
  integer :: k
!f2py intent(in,out,copy) qv
!f2py depend(nk) qv_init,qv

  do k = 1,nk
     if (z(k) < z_max) qv(k) = amax1(qv(k), qv_init(k)*fraction)
  enddo
end subroutine limit_drying
