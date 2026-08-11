from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    congress_api_key: str | None = None
    congress_api_base_url: str = "https://api.congress.gov/v3"

    openstates_api_key: str | None = None
    openstates_api_base_url: str = "https://v3.openstates.org"

    # Groq — used for plain-language bill summarization and personalized
    # impact estimates (OpenAI-compatible endpoint).
    groq_api_key: str | None = None
    groq_api_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "llama-3.3-70b-versatile"

    # Pinecone — vector DB for ballot-measure RAG explain pipeline
    pinecone_api_key: str | None = None
    pinecone_host: str | None = None
    pinecone_embedding_model: str = "all-MiniLM-L6-v2"

    census_geocoder_base_url: str = "https://geocoding.geo.census.gov/geocoder"
    census_gazetteer_zcta_url: str = (
        "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_zcta_national.zip"
    )

    # OpenStreetMap's Overpass API — free, no key required. Used to find
    # real nearby healthcare facilities for a ZIP's centroid.
    overpass_api_base_url: str = "https://overpass-api.de/api/interpreter"

    database_url: str = "sqlite:///./legis.db"

    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
