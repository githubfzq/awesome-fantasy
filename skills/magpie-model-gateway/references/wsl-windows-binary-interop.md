# WSL → Windows binary interop: env vars, HOME, and config overrides

Verified 2026-11 on WSL (Ubuntu) driving a native Windows executable
(`opencode.exe`) installed under `%APPDATA%\npm`.

## The trap that silently invalidates experiments

**WSL environment variables are NOT inherited by Windows processes.** Setting
`FOO=bar` in the WSL shell and then running a `.exe` does nothing to that
process's environment.

```bash
FOO=bar /mnt/c/path/to/app.exe     # app sees NO FOO
```

To forward a variable, WSL needs `WSLENV`:

```bash
export WSLENV=FOO/u                 # /u = include when crossing WSL→Windows
FOO=bar /mnt/c/path/to/app.exe      # app now sees FOO=bar
```

`WSLENV` semantics worth knowing:
- `<name>/u` — forward the variable into the Windows process.
- `<name>/p` — translate the PATH from Windows form to the WSL form.
- Without `/u` the variable is simply not passed.

**Even `WSLENV=FOO/u` was not sufficient in this session** for a Go/bundled
binary that resolves its own config: the variable was forwarded but the app
still behaved as if it were unset. Verify forwarding actually landed rather
than assuming.

## HOME / XDG_CONFIG_HOME overrides do NOT work

A native Windows binary resolves `HOME`/`USERPROFILE`/`APPDATA`/`LOCALAPPDATA`
from the **Windows** environment, not from the WSL shell. Overriding
`HOME=/tmp/fakehome` or `XDG_CONFIG_HOME=...` when launching a `.exe` from
WSL changes nothing — the app keeps reading `%USERPROFILE%`.

Consequence for isolation testing: **the only way to change what a Windows
app reads is to edit the real Windows config path**, e.g.

```
/mnt/c/Users/<user>/.config/opencode/opencode.jsonc
/mnt/c/Users/<user>/.omo/omo.jsonc
```

Back it up first and restore it byte-for-byte afterwards (verify with
`sha256sum`).

## Reliable way to set an env var for a Windows binary from WSL

Wrap in `cmd.exe` + a `.bat` file on the Windows side:

```bat
@echo off
set "MY_VAR=%VALUE%"
cd /d D:\some\dir
"C:\path\to\app.exe" acp --cwd D:\some\dir
```

Invoke from WSL:

```bash
/mnt/c/Windows/System32/cmd.exe /c 'C:\Users\<u>\probe.bat'
```

`cmd.exe` is at `/mnt/c/Windows/System32/cmd.exe` — note that bare `cmd.exe`
is often NOT on the WSL PATH.

## Quoting: cmd.exe truncates args at the first space

`cmd.exe /c "node script.js some long prompt with spaces"` silently truncates
the argument at the first space. For long prompt strings, write the text to a
file on the Windows side and have the script read the file path, rather than
passing the text inline.

## Windows-side Node is a good host for probes

`/mnt/c/Windows/System32/cmd.exe /c "node --version"` → v24.x. Because Node on
Windows can spawn other Windows binaries with a correct `env` object, a
Node probe script is the cleanest way to run a Windows binary with a precisely
crafted environment (this is how `OPENCODE_CONFIG_CONTENT` was set reliably).

## Verifying whether a config actually took effect

Do not infer it. Ask the tool itself:

```bash
cd /mnt/d/some/dir && /mnt/c/.../app.exe debug config > /tmp/out.json
```

Then assert on the emitted JSON. `debug config --pure` is not a substitute for
reading the effective merged config — you want the merged view to confirm
whether a plugin or override layer changed your values.

## Cleanup discipline

Probes create files on the Windows side (bat wrappers, config fixtures, test
output inside the user's vault). Track them explicitly and delete them at the
end; state their absolute Windows paths to the user if any remain.
