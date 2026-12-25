"""Run Django HTTP and the Telegram polling bot in one Render web service.

Both child processes are supervised: if either exits unexpectedly, the service
exits with a non-zero status so Render can restart the complete application.
"""
import asyncio
import os
import signal
import sys


async def stop_process(process: asyncio.subprocess.Process) -> None:
    if process.returncode is not None:
        return
    process.terminate()
    try:
        await asyncio.wait_for(process.wait(), timeout=15)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()


async def main() -> int:
    missing = [
        key for key in ("BOT_TOKEN", "DATABASE_URL")
        if not os.getenv(key, "").strip()
    ]
    if missing:
        raise RuntimeError(
            "Required Render environment variables are missing: "
            + ", ".join(missing)
        )

    port = os.getenv("PORT", "10000")
    web = None
    bot = None
    shutdown = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, shutdown.set)
        except NotImplementedError:
            pass

    try:
        web = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "gunicorn",
            "config.wsgi:application",
            "--bind",
            f"0.0.0.0:{port}",
            "--workers",
            "1",
            "--threads",
            "4",
            "--timeout",
            "120",
        )
        bot = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "bot.run",
        )

        web_exit = asyncio.create_task(web.wait())
        bot_exit = asyncio.create_task(bot.wait())
        shutdown_wait = asyncio.create_task(shutdown.wait())

        done, pending = await asyncio.wait(
            {web_exit, bot_exit, shutdown_wait},
            return_when=asyncio.FIRST_COMPLETED,
        )

        for task in pending:
            task.cancel()

        if shutdown_wait in done:
            print("Shutdown signal received; stopping Django and Telegram bot.")
            return 0

        if web_exit in done:
            print(f"Django web process exited with code {web.returncode}.")
        if bot_exit in done:
            print(f"Telegram bot process exited with code {bot.returncode}.")

        return 1
    finally:
        processes = [p for p in (bot, web) if p is not None]
        await asyncio.gather(*(stop_process(p) for p in processes))


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
