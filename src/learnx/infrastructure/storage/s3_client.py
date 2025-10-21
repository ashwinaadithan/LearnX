from typing import Optional, BinaryIO
import boto3
from botocore.exceptions import ClientError
from botocore.config import Config
import structlog

from learnx.config import settings

logger = structlog.get_logger(__name__)


class S3Client:
    """S3/MinIO storage client wrapper."""
    
    def __init__(self):
        self._client = None
        self._bucket = settings.s3_bucket
    
    def connect(self) -> None:
        """Initialize S3 client."""
        if self._client is not None:
            return
        
        config = Config(
            region_name=settings.s3_region,
            signature_version='s3v4',
            retries={'max_attempts': 3, 'mode': 'adaptive'}
        )
        
        self._client = boto3.client(
            's3',
            endpoint_url=settings.s3_endpoint if settings.s3_endpoint else None,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            config=config,
            use_ssl=settings.s3_use_ssl
        )
        
        # Ensure bucket exists
        self._ensure_bucket()
        
        logger.info("s3_client_initialized", bucket=self._bucket)
    
    def _ensure_bucket(self) -> None:
        """Create bucket if it doesn't exist."""
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404':
                # Bucket doesn't exist, create it
                try:
                    if settings.s3_region == 'us-east-1':
                        self._client.create_bucket(Bucket=self._bucket)
                    else:
                        self._client.create_bucket(
                            Bucket=self._bucket,
                            CreateBucketConfiguration={'LocationConstraint': settings.s3_region}
                        )
                    logger.info("s3_bucket_created", bucket=self._bucket)
                except ClientError as create_error:
                    logger.error("s3_bucket_creation_failed", error=str(create_error))
                    raise
    
    def upload_file(
        self,
        file_path: str,
        object_key: str,
        metadata: Optional[dict] = None
    ) -> bool:
        """
        Upload file to S3.
        
        Args:
            file_path: Local file path
            object_key: S3 object key
            metadata: Optional metadata dict
        
        Returns:
            True if successful
        """
        try:
            extra_args = {}
            if metadata:
                extra_args['Metadata'] = metadata
            
            self._client.upload_file(file_path, self._bucket, object_key, ExtraArgs=extra_args)
            logger.info("s3_upload_success", key=object_key)
            return True
            
        except ClientError as e:
            logger.error("s3_upload_failed", key=object_key, error=str(e))
            return False
    
    def upload_fileobj(
        self,
        file_obj: BinaryIO,
        object_key: str,
        metadata: Optional[dict] = None
    ) -> bool:
        """Upload file object to S3."""
        try:
            extra_args = {}
            if metadata:
                extra_args['Metadata'] = metadata
            
            self._client.upload_fileobj(file_obj, self._bucket, object_key, ExtraArgs=extra_args)
            logger.info("s3_upload_fileobj_success", key=object_key)
            return True
            
        except ClientError as e:
            logger.error("s3_upload_fileobj_failed", key=object_key, error=str(e))
            return False
    
    def download_file(self, object_key: str, file_path: str) -> bool:
        """Download file from S3."""
        try:
            self._client.download_file(self._bucket, object_key, file_path)
            logger.info("s3_download_success", key=object_key)
            return True
        except ClientError as e:
            logger.error("s3_download_failed", key=object_key, error=str(e))
            return False
    
    def get_object(self, object_key: str) -> Optional[bytes]:
        """Get object content as bytes."""
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=object_key)
            content = response['Body'].read()
            logger.info("s3_get_success", key=object_key, size=len(content))
            return content
        except ClientError as e:
            logger.error("s3_get_failed", key=object_key, error=str(e))
            return None
    
    def delete_object(self, object_key: str) -> bool:
        """Delete object from S3."""
        try:
            self._client.delete_object(Bucket=self._bucket, Key=object_key)
            logger.info("s3_delete_success", key=object_key)
            return True
        except ClientError as e:
            logger.error("s3_delete_failed", key=object_key, error=str(e))
            return False
    
    def list_objects(self, prefix: str = "") -> list:
        """List objects with optional prefix."""
        try:
            response = self._client.list_objects_v2(Bucket=self._bucket, Prefix=prefix)
            objects = response.get('Contents', [])
            return [obj['Key'] for obj in objects]
        except ClientError as e:
            logger.error("s3_list_failed", prefix=prefix, error=str(e))
            return []
    
    def generate_presigned_url(
        self,
        object_key: str,
        expiration: int = 3600,
        method: str = 'get_object'
    ) -> Optional[str]:
        """Generate presigned URL for object access."""
        try:
            url = self._client.generate_presigned_url(
                method,
                Params={'Bucket': self._bucket, 'Key': object_key},
                ExpiresIn=expiration
            )
            return url
        except ClientError as e:
            logger.error("s3_presigned_url_failed", key=object_key, error=str(e))
            return None


# Global S3 client instance
_s3_client: Optional[S3Client] = None


def get_s3_client() -> S3Client:
    """Get or create global S3 client."""
    global _s3_client
    
    if _s3_client is None:
        _s3_client = S3Client()
        _s3_client.connect()
    
    return _s3_client
