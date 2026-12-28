from getpass import getpass

from jarvis.security import CredentialVault

ALLOWED = {"openai", "anthropic", "google"}


def main() -> None:
    print("JARVIS provider credential setup")
    print("The key is entered without terminal echo and stored in the OS credential vault.")
    provider = input("Provider (openai/anthropic/google): ").strip().lower()
    if provider not in ALLOWED:
        raise SystemExit("Unsupported provider.")
    secret = getpass("API key: ").strip()
    if not secret:
        raise SystemExit("No key entered; nothing was saved.")
    CredentialVault().set_secret(provider, secret)
    print(f"Saved {provider} credential to the operating-system credential vault.")


if __name__ == "__main__":
    main()
