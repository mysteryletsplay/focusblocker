# FocusBlocker

A self-control website blocker for Windows. It blocks domains via the hosts file, and removing the block requires a mandatory **24-hour waiting period** plus a second confirmation.

> This is a commitment device, not tamper-proof security. Anyone with admin rights can remove it by hand. It only adds enough friction to stop an impulsive click.

## Requirements
- Windows 10/11, Python 3.8+
- A command prompt or PowerShell started **as Administrator**

## Usage
```
python focusblocker.py install                      # set up background tasks (re-apply block every minute and at logon)
python focusblocker.py block youtube.com reddit.com # block sites (www. is included automatically)
python focusblocker.py status                       # show blocked sites and remaining wait time
python focusblocker.py unblock                      # 1st run: start 24h timer. After 24h: confirm with "yes"
python focusblocker.py cancel                       # cancel a pending unblock request (block stays)
python focusblocker.py uninstall                    # same 24h logic, then removes the tasks
```

## How it works
- State is stored in `C:\ProgramData\FocusBlocker\state.json`.
- Two scheduled tasks call `enforce`, which rewrites the FocusBlocker section of the hosts file.
- While a request is pending, the sites stay blocked.

## License
MIT
