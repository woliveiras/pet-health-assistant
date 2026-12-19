import os


def model(provider):
    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=os.getenv("OLLAMA_MODEL", "qwen3.5:9b"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11435"),
            temperature=0,
            reasoning=False,
        )
    if provider != "gemini":
        raise ValueError("Unknown provider")
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise ValueError("Set GEMINI_API_KEY in agent/.env or select --provider ollama")
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        api_key=key,
        timeout=45,
        max_retries=1,
    )
