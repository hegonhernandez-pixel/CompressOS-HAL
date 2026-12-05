#!/usr/bin/env python3
"""Block on inotify; wake only for model storage events. Never run inference."""
import ctypes, os, select, struct, time, json, pathlib, stat
MASK=0x1|0x2|0x8|0x20|0x80|0x100|0x200|0x400|0x800
def main():
    config=json.load(open('/etc/compresso/build-001-profile.json'))['runtime']
    root=pathlib.Path('/mnt/compresso-models')
    libc=ctypes.CDLL(None,use_errno=True)
    fd=libc.inotify_init1(os.O_CLOEXEC|os.O_NONBLOCK)
    if fd<0: raise OSError(ctypes.get_errno(),'inotify')
    watched={}
    last={}
    def refresh():
        for p in [root,root/'bonsai',root/'skyreels']:
            if p.is_dir() and not p.is_symlink():
                wd=libc.inotify_add_watch(fd,os.fsencode(p),MASK)
                if wd>=0: watched[wd]=p
    print('LISTENING',flush=True)
    while True:
        refresh()
        if not select.select([fd],[],[],10)[0]: continue
        data=os.read(fd,65536)
        off=0
        while off+16<=len(data):
            wd,mask,cookie,n=struct.unpack_from('iIII',data,off)
            name=data[off+16:off+16+n].split(b'\0',1)[0]
            off+=16+n
            parent=watched.get(wd)
            if parent is None or parent==root or not name: continue
            model=parent.name
            now=time.monotonic()
            if now-last.get(model,-100)<30: continue
            last[model]=now
            print('WATCHDOG_WAKE',model,flush=True)
            policy=config['preload'][model]
            if not policy['enabled'] or policy.get('requires_verified_runtime'): continue
            available=int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))
            if available<config['minimum_available_ram_mib']*1024: continue
            # Advisory page-cache read ahead only, never allocates GTT.
            if not os.path.ismount(root): continue
            try:
                f=os.open(parent/os.fsdecode(name),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
                try:
                    st=os.fstat(f)
                    if stat.S_ISREG(st.st_mode) and hasattr(os,'posix_fadvise'):
                        os.posix_fadvise(f,0,min(st.st_size,policy['max_mib']*1048576),os.POSIX_FADV_WILLNEED)
                        print('READAHEAD_REQUESTED',model,flush=True)
                finally: os.close(f)
            except OSError: pass
if __name__=='__main__': main()
