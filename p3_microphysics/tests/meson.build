# With the flags and on the platform that produced the reference output, the match must
# be exact. Otherwise the differences must stay within reference/limits.json.
check_args = [files('check_kin1d.py'), execld, '--data-dir', data_dir]
if get_option('checked') and host_machine.system() == 'darwin' and host_machine.cpu_family() == 'aarch64' and fc.get_id() == 'gcc'
  check_args += '--exact'
endif

test('kin1d', py, args: check_args, timeout: 300)

# The binary copies of the lookup tables, written as text and read by P3 again
test('tables', py, args: [files('check_tables.py'), save_tables, data_dir], timeout: 300)
