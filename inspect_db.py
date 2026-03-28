import os
import asyncio
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

async def inspect_db():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_ANON_KEY")
    
    if not url or not key:
        print("Supabase credentials missing!")
        return

    client = create_client(url, key)
    
    try:
        # Inspect 'clients' table columns
        res = client.table("clients").select("*").limit(1).execute()
        if res.data:
            print(f"Columns in 'clients': {list(res.data[0].keys())}")
        else:
            print("'clients' table is empty.")
            # Try to get columns by inserting an empty dict? No.
            # Just try id/name first.
            try:
                client.table("clients").insert({"id": "test", "name": "Test"}).execute()
                print("Inserted 'test' client successfully (id/name only).")
                client.table("clients").delete().eq("id", "test").execute()
            except Exception as e:
                print(f"Error inserting id/name: {e}")
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(inspect_db())
