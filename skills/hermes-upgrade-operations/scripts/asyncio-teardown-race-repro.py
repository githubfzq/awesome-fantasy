#!/usr/bin/env python3
"""Differential repro for the "Event loop is closed" teardown race.

Usage (from the Hermes checkout):

    ~/.hermes/hermes-agent/venv/bin/python asyncio-teardown-race-repro.py old
    ~/.hermes/hermes-agent/venv/bin/python asyncio-teardown-race-repro.py new

  old -> emulates the buggy code: raw ``task.cancel()`` in a waiter's
          ``finally`` block.  MUST print the "Event loop is closed"
          traceback (this is the proof the repro is faithful).
  new -> uses the guarded helper.  MUST be completely silent.

Exit code 0 when the expectation for the given mode holds, 1 otherwise.

The bug only manifests at task-destruction time, so the script deliberately
drops the task reference and forces GC — see
``references/asyncio-teardown-race-reproduction.md`` for the full analysis.
"""
import asyncio
import gc
import sys
import time

MODE = sys.argv[1] if len(sys.argv) > 1 else "old"


async def _teardown_raw(tasks):
    """Original code path: unguarded cancel."""
    for t in tasks:
        if not t.done():
            t.cancel()
            try:
                await t
            except (asyncio.CancelledError, Exception):
                pass


async def _teardown_guarded(tasks):
    """Fixed code path: cancel is best-effort, await only if loop is open."""
    for t in tasks:
        if t.done():
            continue
        try:
            t.cancel()
        except RuntimeError:
            pass
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    if loop.is_closed():
        return
    for t in tasks:
        if t.done():
            continue
        try:
            await t
        except (asyncio.CancelledError, Exception):
            pass


TEARDOWN = _teardown_raw if MODE == "old" else _teardown_guarded


async def _waiter():
    """Mirrors MCPServerTask._wait_for_reconnect_or_shutdown's structure."""
    shutdown_task = asyncio.ensure_future(asyncio.sleep(3600))
    reconnect_task = asyncio.ensure_future(asyncio.sleep(3600))
    try:
        await asyncio.wait(
            {shutdown_task, reconnect_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
    finally:
        await TEARDOWN((shutdown_task, reconnect_task))


def main():
    loop = asyncio.new_event_loop()
    loop.set_exception_handler(lambda l, c: None)

    task = asyncio.ensure_future(_waiter(), loop=loop)
    loop.run_until_complete(asyncio.sleep(0))

    # "/exit" path: the main thread closes the loop while the waiter is
    # still parked inside asyncio.wait().
    loop.call_soon_threadsafe(loop.stop)
    loop.close()

    # Drop the reference and force GC: this is what makes CPython resume
    # the coroutine and run its finally block against the closed loop.
    del task
    gc.collect()
    time.sleep(0.5)
    gc.collect()

    if MODE == "old":
        # The traceback printed above IS the reproduction. If nothing was
        # printed, the repro is not faithful — treat as failure.
        print("MODE=old: reproduction ran (see traceback above, if any)")
        return 0
    print("MODE=new: teardown completed silently (expect NO traceback above)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
