import sys


def stage(message: str) -> None:
    print(f"==> {message}")


def item(name: str) -> None:
    sys.stdout.write(f"\r\x1b[K    {name}")
    sys.stdout.flush()


def done(count: int) -> None:
    sys.stdout.write(f"\r\x1b[K    {count} done\n")
    sys.stdout.flush()
