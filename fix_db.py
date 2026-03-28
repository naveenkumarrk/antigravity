import os
import asyncio
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

async def fix_db():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_ANON_KEY")
    
    if not url or not key:
        print("Supabase credentials missing!")
        return

    client = create_client(url, key)
    
    # Correct columns for 'clients' table
    try:
        data = {
            "id": "default",
            "business_name": "Default Client",
            "plan": "free",
            "monthly_call_limit": 500,
            "monthly_minute_limit": 1000,
            "max_call_duration_seconds": 300,
            "max_turns_per_call": 20,
            "active": True
        }
        
        # Check if it exists first
        res = client.table("clients").select("*").eq("id", "default").execute()
        if not res.data:
            print("Inserting 'default' client into 'clients' table...")
            client.table("clients").insert(data).execute()
            print("Success!")
        else:
            print("'default' client already exists.")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(fix_db())
