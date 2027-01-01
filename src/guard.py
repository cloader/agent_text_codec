#!/usr/bin/env python3
"""Optional Linux test harness. Add a syscall filter and resource caps before running trusted code.
The filter is inherited by the compiler and by the native decoding core.
This is not filesystem isolation. Only test code with pinned sources.
"""
import ctypes,errno,os,resource,sys,socket
def offline():
    lib=ctypes.CDLL('libseccomp.so.2')
    lib.seccomp_init.argtypes=[ctypes.c_uint32]
    lib.seccomp_init.restype=ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype=ctypes.c_int
    lib.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint]
    lib.seccomp_rule_add.restype=ctypes.c_int
    lib.seccomp_load.argtypes=[ctypes.c_void_p]
    lib.seccomp_load.restype=ctypes.c_int
    lib.seccomp_release.argtypes=[ctypes.c_void_p]
    lib.seccomp_release.restype=None
    policy=lib.seccomp_init(0x7fff0000)
    if not policy:raise RuntimeError('no filter')
    try:
        for name in 'socket socketpair connect bind listen accept accept4 sendto sendmsg sendmmsg recvfrom recvmsg recvmmsg io_uring_setup'.split():
            nr=lib.seccomp_syscall_resolve_name(name.encode())
            if nr<0 or lib.seccomp_rule_add(policy,0x50000|errno.EPERM,nr,0):
                raise RuntimeError('filter rule failure '+name)
        if lib.seccomp_load(policy):raise RuntimeError('filter setup failure')
    finally:lib.seccomp_release(policy)
    for family in (socket.AF_INET,socket.AF_INET6,socket.AF_UNIX):
        try:socket.socket(family).close()
        except OSError as e:
            if e.errno==errno.EPERM:continue
            raise
        raise RuntimeError('network was not disabled')
    for limit,bound in ((resource.RLIMIT_AS,3<<30),(resource.RLIMIT_FSIZE,320<<20),(resource.RLIMIT_CPU,7200)):
        soft,hard=resource.getrlimit(limit)
        resource.setrlimit(limit,(min([bound]+[x for x in (soft,hard) if x>=0]),hard))
if __name__=='__main__':
    offline()
    if len(sys.argv)==1:print('Socket filter active')
    elif len(sys.argv)==2:
        exe=sys.executable
        os.execv(exe,[exe,'-I','-S',*sys.argv[1:]])
    else:raise SystemExit('guard.py TRUSTED_DECODER')
