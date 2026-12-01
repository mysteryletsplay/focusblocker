# FocusBlocker

**FocusBlocker is a website blocker for when you need to focus, for example while studying.** Block distracting sites like TikTok, Instagram, YouTube or Twitch, and the block can only be removed after a mandatory **24-hour waiting period**.

That's the whole idea: an impulsive "just five minutes" click is not enough to get around it. If you still want the sites back after 24 hours, you confirm a second time, and only then are they unblocked.

> This is a commitment device, not tamper-proof security. Anyone with admin rights can remove it by hand. It only adds enough friction to stop an impulsive decision.

## Requirements
- Windows 10/11 and Python 3.8+ (no extra packages)
- A command prompt or PowerShell started **as Administrator**

## Quick start
```
python focusblocker.py install
python focusblocker.py block tiktok.com instagram.com youtube.com twitch.tv
```

## Commands
| Command | What it does |
|---|---|
| `install` | Sets up two scheduled tasks that re-apply the block every minute and at every logon |
| `block <domains...>` | Blocks the given sites (`www.` is included automatically) |
| `status` | Shows blocked sites and the remaining waiting time |
| `unblock` | 1st run: starts the 24h timer (sites stay blocked). After 24h: asks for confirmation, then unblocks |
| `cancel` | Cancels a pending unblock request, the block stays |
| `uninstall` | Same 24h logic as `unblock`, then removes the scheduled tasks |

## How it works
- Blocked domains are written to the Windows hosts file and point to `0.0.0.0`.
- State is stored in `C:\ProgramData\FocusBlocker\state.json`.
- The scheduled tasks call `enforce`, which restores the hosts entries if they are edited or removed.
- While an unblock request is pending, the sites stay blocked.

## License
MIT, free to use, modify and share.
