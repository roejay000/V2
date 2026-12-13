import os
from datetime import datetime, timezone
from dotenv import load_dotenv


def main() -> None:
    load_dotenv()

    required_vars = [
        "SUPABASE_URL",
        "SUPABASE_SERVICE_ROLE_KEY",
        "MARKET_DATA_API_KEY",
    ]
    missing = [name for name in required_vars if not os.getenv(name)]

    now_utc = datetime.now(timezone.utc).isoformat()
    bot_id = os.getenv("BOT_ID", "mnq_v1_paper")

    print(f"[{now_utc}] Starting MNQ paper bot runner (bot_id={bot_id})")
    if missing:
        print(f"Warning: Missing environment variables: {', '.join(missing)}")
        print("Add them to .env locally or to GitHub Actions Secrets before running live checks.")
        return

    from supabase import create_client

    client = create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SERVICE_ROLE_KEY"],
    )
    res = client.table("bot_state").select("*").eq("id", bot_id).execute()
    print(f"Connected to Supabase. Current bot_state rows: {len(res.data)}")


if __name__ == "__main__":
    main()
