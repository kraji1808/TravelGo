"""DynamoDB database connection singleton."""
from config import Config
from models.dynamodb_service import DynamoDBService

_db = None


def get_db():
    """Get DynamoDB service instance (singleton)."""
    global _db
    if _db is None:
        _db = DynamoDBService(
            access_key=Config.AWS_ACCESS_KEY_ID,
            secret_key=Config.AWS_SECRET_ACCESS_KEY,
            region=Config.AWS_REGION,
            table_name=Config.DYNAMODB_TABLE_NAME,
        )
    return _db
