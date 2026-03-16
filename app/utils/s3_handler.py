import logging
import re
import boto3
from botocore.exceptions import ClientError
from fastapi import HTTPException
from app.config import settings

logger = logging.getLogger(__name__)

# Initialize boto3 client
s3_client = None
if (
    settings.AWS_ACCESS_KEY_ID
    and settings.AWS_SECRET_ACCESS_KEY
    and settings.AWS_REGION_NAME
):
    s3_client = boto3.client(
        "s3",
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION_NAME,
    )


def generate_presigned_url(object_key: str, expiration: int = None) -> str:
    """
    Generate a presigned URL for the S3 object.
    """
    if not s3_client or not settings.AWS_S3_BUCKET_NAME:
         logger.warning("AWS S3 is not configured, returning original key as url fallback.")
         return object_key
    
    expiry = expiration or settings.S3_PRESIGNED_URL_EXPIRY_SECONDS

    try:

        
        url = s3_client.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': settings.AWS_S3_BUCKET_NAME,
                'Key': object_key
            },
            ExpiresIn=expiry
        )
        return url
    except Exception as e:
        logger.error(f"Error generating presigned URL for {object_key}: {e}")
        return object_key # Return raw key on error so UI handles it gracefully
