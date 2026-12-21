# Inspect a local command

[Open the diagram](preparer-une-commande-locale.frog)

Trace echo FROG to the text, exit code and error outputs.

## Try it

Requires a host authorization for the exact command, executable and working directory. Echo FROG returns a line of text and exit code 0. No implicit shell.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-command_line `` (`` string ``) = `` "cmd.exe /d /c echo FROG" ``
- `` input-wait_until_completion `` (`` bool ``) = `` true ``
- `` input-run_minimized `` (`` bool ``) = `` true ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.system_exec.worked ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.system_exec ``
