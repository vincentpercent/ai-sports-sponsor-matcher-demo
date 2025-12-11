from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    # ProxyAPI (OpenAI-совместимый)
    OPENAI_BASE_URL: str = Field(...)
    OPENAI_API_KEY: str = Field(...)
    OPENAI_MODEL: str = Field("gpt-4o-mini")  # ← дешёвая модель по умолчанию

    # Поиск
    SEARCH_LANG: str = Field("ru")
    SEARCH_REGION: str = Field("ru")
    SEARCH_PROVIDERS: str = Field("duckduckgo,yandex,brave")  # порядок фоллбеков

    # Лимиты и таймауты
    REQUEST_TIMEOUT: int = Field(20)
    MAX_PAGES_PER_SITE: int = Field(8)
    MAX_DEPTH: int = Field(2)
    CONCURRENT_REQUESTS: int = Field(6)

    # Новости
    NEWS_DAYS: int = Field(120)

    # Прокси (опционально)
    HTTP_PROXY: str | None = None
    HTTPS_PROXY: str | None = None

    # Excel и лимит компаний
    COMPANIES_XLSX: str = Field("database_example.xlsx")
    LIMIT_COMPANIES: int = Field(10)

    class Config:
        env_file = ".env"

settings = Settings()
