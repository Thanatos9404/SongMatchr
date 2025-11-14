"""Verify database tables exist."""

import asyncio
from sqlalchemy import text
from app.db.session import engine, init_db
import structlog

logger = structlog.get_logger()


async def verify_tables():
    """Check if all required tables exist."""
    
    expected_tables = [
        'users',
        'images',
        'recommendations',
        'feedbacks',
        'user_tracks',
        'trending_tracks',
        'training_data',
    ]
    
    print("\n" + "="*50)
    print("Verifying Database Tables")
    print("="*50 + "\n")
    
    try:
        async with engine.connect() as conn:
            # Get list of tables
            result = await conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )
            existing_tables = [row[0] for row in result]
            
            print(f"Found {len(existing_tables)} tables:\n")
            
            all_exist = True
            for table in expected_tables:
                exists = table in existing_tables
                status = "✓" if exists else "✗"
                print(f"  {status} {table}")
                if not exists:
                    all_exist = False
            
            print("\n" + "="*50)
            
            if all_exist:
                print("✓ All required tables exist!")
                print("="*50 + "\n")
                return True
            else:
                print("✗ Some tables are missing!")
                print("\nTo fix this, run:")
                print("  python -c \"from app.db.session import init_db; import asyncio; asyncio.run(init_db())\"")
                print("="*50 + "\n")
                return False
                
    except Exception as e:
        print(f"✗ Error connecting to database: {e}")
        print("\nPlease check:")
        print("  1. PostgreSQL is running")
        print("  2. Database 'songmatchr' exists")
        print("  3. backend\\.env has correct DATABASE_URL")
        print("="*50 + "\n")
        return False


async def create_tables_if_missing():
    """Create tables if they don't exist."""
    print("Creating missing tables...\n")
    try:
        await init_db()
        print("✓ Tables created successfully!\n")
        return True
    except Exception as e:
        print(f"✗ Error creating tables: {e}\n")
        return False


async def main():
    """Main verification function."""
    exists = await verify_tables()
    
    if not exists:
        print("Attempting to create tables...\n")
        success = await create_tables_if_missing()
        
        if success:
            print("Verifying again...\n")
            await verify_tables()
        else:
            print("Failed to create tables. Please check the error above.")
            return False
    
    return True


if __name__ == "__main__":
    result = asyncio.run(main())
    exit(0 if result else 1)
