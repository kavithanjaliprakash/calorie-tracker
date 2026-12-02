"""Read secrets the same way inside Streamlit and in plain Python scripts."""
import pathlib
import tomllib

_SECRETS_FILE = pathlib.Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"


def get_secret(key: str, default: str | None = None) -> str | None:
    # Inside a running Streamlit app, use st.secrets (also works on Streamlit Cloud).
    try:
        import streamlit as st
        from streamlit.runtime import exists

        if exists() and key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    # In scripts, read .streamlit/secrets.toml directly.
    if _SECRETS_FILE.exists():
        with open(_SECRETS_FILE, "rb") as f:
            data = tomllib.load(f)
        if key in data:
            return data[key]
    return default
