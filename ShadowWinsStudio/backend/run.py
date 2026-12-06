import os
import uvicorn


def main() -> None:
    host = os.environ.get("SHADOWWINS_HOST", "127.0.0.1")
    port = int(os.environ.get("SHADOWWINS_PORT", "8765"))
    reload_flag = os.environ.get("SHADOWWINS_RELOAD", "0") == "1"
    uvicorn.run("app.main:app", host=host, port=port, reload=reload_flag)


if __name__ == "__main__":
    main()
