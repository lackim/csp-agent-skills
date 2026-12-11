Our ground segment application links this libcsp (2.1) and downloads files from the satellite with `csp_sfp_recv()`. A few times a week the process dies during a downlink, with glibc reporting `malloc(): corrupted top size` or a segfault inside `free()`. It happens more often on noisy passes. The flight software and the link settings have not changed.

Find the cause and fix it in this repository.
