import uvicorn

from app.config.settings import Settings


def main() -> None:
    """Run the FastAPI server using configured host and port."""
    settings = Settings()
    uvicorn.run(
        "app.infrastructure.fastapi.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=False,
    )


if __name__ == "__main__":
    main()
