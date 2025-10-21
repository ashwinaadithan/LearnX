import sys
from pathlib import Path

# Add src to Python path
project_root = Path(__file__).parent.parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

import asyncio
import structlog

# Now imports will work
from learnx.infrastructure.database.session import init_db, get_db_context
from learnx.domain.entities import User
from learnx.config import settings

logger = structlog.get_logger(__name__)


async def main():
    """Initialize database."""
    try:
        logger.info("Initializing database schema...")
        
        # Create tables
        init_db()
        
        logger.info("Database initialized successfully!")
        
        # Create demo user
        with get_db_context() as session:
            demo_user = session.query(User).filter_by(username="demo").first()
            
            if not demo_user:
                import bcrypt
                password_hash = bcrypt.hashpw(b"demo1234", bcrypt.gensalt()).decode()
                
                demo_user = User(
                    username="demo",
                    email="demo@learnx.com",
                    password_hash=password_hash,
                    topic="Python Programming",
                    days=30,
                    minutes_per_day=60,
                    skill_level="beginner"
                )
                session.add(demo_user)
                session.commit()
                
                logger.info("Demo user created", username="demo", password="demo1234")
                print("\n✅ Demo user created!")
                print("   Username: demo")
                print("   Password: demo1234")
            else:
                logger.info("Demo user already exists")
                print("\n✅ Demo user already exists!")
        
        print("\n🎉 Database initialization complete!")
        return True
        
    except Exception as e:
        logger.error("Database initialization failed", error=str(e), exc_info=True)
        print(f"\n❌ Error: {str(e)}")
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)