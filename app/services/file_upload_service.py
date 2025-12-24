"""
File upload and media management service
"""
import os
import uuid
import hashlib
import mimetypes
from datetime import datetime
from typing import List, Optional, Dict, Any, Tuple, BinaryIO
from PIL import Image, ImageOps
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import magic
from fastapi import UploadFile, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import Column, String, Integer, DateTime, Text, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.ext.declarative import declarative_base

from app.database import Base
from app.schemas.upload import (
    ImageUploadResponse,
    FileValidationResult,
    ThumbnailConfig,
    BulkUploadResponse,
    FileCleanupResult,
    StorageUsageStats,
    ImageMetadata
)

# File storage model
class FileRecord(Base):
    __tablename__ = "file_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    file_id = Column(String(255), unique=True, nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    file_type = Column(String(100), nullable=False)
    file_size = Column(Integer, nullable=False)
    folder = Column(String(100), nullable=False, index=True)
    s3_key = Column(String(500), nullable=False)
    original_url = Column(String(1000), nullable=False)
    thumbnail_urls = Column(Text, nullable=True)  # JSON string
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    description = Column(Text, nullable=True)
    tags = Column(ARRAY(String), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<FileRecord(id={self.id}, file_id='{self.file_id}', filename='{self.original_filename}')>"


class FileUploadService:
    """Service for handling file uploads and media management"""
    
    # Supported file types
    ALLOWED_IMAGE_TYPES = {
        'image/jpeg': ['.jpg', '.jpeg'],
        'image/png': ['.png'],
        'image/webp': ['.webp']
    }
    
    # File size limits (in bytes)
    MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB
    
    # Thumbnail configurations
    THUMBNAIL_CONFIGS = {
        'small': ThumbnailConfig(size='small', width=150, height=150, quality=85),
        'medium': ThumbnailConfig(size='medium', width=300, height=300, quality=90),
        'large': ThumbnailConfig(size='large', width=600, height=600, quality=95)
    }
    
    # Folder configurations
    ALLOWED_FOLDERS = {
        'meal': 'meal-images',
        'workout': 'workout-images', 
        'avatar': 'avatars',
        'challenge': 'challenge-images'
    }

    def __init__(self, db: Session, aws_access_key: str = None, aws_secret_key: str = None, 
                 s3_bucket: str = None, s3_region: str = 'us-east-1'):
        self.db = db
        self.s3_bucket = s3_bucket or os.getenv('S3_BUCKET_NAME')
        
        # Initialize S3 client
        try:
            if aws_access_key and aws_secret_key:
                self.s3_client = boto3.client(
                    's3',
                    aws_access_key_id=aws_access_key,
                    aws_secret_access_key=aws_secret_key,
                    region_name=s3_region
                )
            else:
                # Use default credentials (IAM role, environment variables, etc.)
                self.s3_client = boto3.client('s3', region_name=s3_region)
        except NoCredentialsError:
            raise HTTPException(
                status_code=500,
                detail="AWS credentials not configured"
            )

    async def upload_image(
        self,
        file: UploadFile,
        user_id: str,
        folder: str,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> ImageUploadResponse:
        """Upload an image file with thumbnail generation"""
        
        # Validate folder
        if folder not in self.ALLOWED_FOLDERS:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid folder. Allowed folders: {list(self.ALLOWED_FOLDERS.keys())}"
            )
        
        # Validate file
        validation_result = await self._validate_file(file)
        if not validation_result.is_valid:
            raise HTTPException(status_code=400, detail=validation_result.error_message)
        
        # Generate unique file ID
        file_id = str(uuid.uuid4())
        
        # Read file content
        file_content = await file.read()
        await file.seek(0)  # Reset file pointer
        
        # Get image metadata
        image_metadata = await self._get_image_metadata(file_content, file.filename)
        
        # Generate S3 key
        file_extension = os.path.splitext(file.filename)[1].lower()
        s3_folder = self.ALLOWED_FOLDERS[folder]
        s3_key = f"{s3_folder}/{user_id}/{file_id}{file_extension}"
        
        try:
            # Upload original image to S3
            original_url = await self._upload_to_s3(
                file_content, s3_key, validation_result.file_type
            )
            
            # Generate and upload thumbnails
            thumbnail_urls = await self._generate_and_upload_thumbnails(
                file_content, s3_folder, user_id, file_id, file_extension
            )
            
            # Save file record to database
            file_record = FileRecord(
                user_id=uuid.UUID(user_id),
                file_id=file_id,
                original_filename=file.filename,
                file_type=validation_result.file_type,
                file_size=validation_result.file_size,
                folder=folder,
                s3_key=s3_key,
                original_url=original_url,
                thumbnail_urls=str(thumbnail_urls),  # Store as JSON string
                width=image_metadata.width,
                height=image_metadata.height,
                description=description,
                tags=tags or []
            )
            
            self.db.add(file_record)
            self.db.commit()
            self.db.refresh(file_record)
            
            return ImageUploadResponse(
                file_id=file_id,
                original_url=original_url,
                thumbnail_urls=thumbnail_urls,
                file_size=validation_result.file_size,
                file_type=validation_result.file_type,
                width=image_metadata.width,
                height=image_metadata.height,
                uploaded_at=file_record.created_at
            )
            
        except Exception as e:
            # Cleanup on failure
            await self._cleanup_failed_upload(s3_key, thumbnail_urls if 'thumbnail_urls' in locals() else {})
            raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

    async def upload_multiple_images(
        self,
        files: List[UploadFile],
        user_id: str,
        folder: str,
        descriptions: Optional[List[str]] = None,
        tags: Optional[List[List[str]]] = None
    ) -> BulkUploadResponse:
        """Upload multiple images"""
        
        successful_uploads = []
        failed_uploads = []
        
        for i, file in enumerate(files):
            try:
                description = descriptions[i] if descriptions and i < len(descriptions) else None
                file_tags = tags[i] if tags and i < len(tags) else None
                
                result = await self.upload_image(file, user_id, folder, description, file_tags)
                successful_uploads.append(result)
                
            except Exception as e:
                failed_uploads.append({
                    'filename': file.filename,
                    'error': str(e),
                    'index': i
                })
        
        return BulkUploadResponse(
            successful_uploads=successful_uploads,
            failed_uploads=failed_uploads,
            total_files=len(files),
            success_count=len(successful_uploads),
            failure_count=len(failed_uploads)
        )

    async def delete_file(self, file_id: str, user_id: str) -> bool:
        """Delete a file and its thumbnails"""
        
        file_record = self.db.query(FileRecord).filter(
            FileRecord.file_id == file_id,
            FileRecord.user_id == uuid.UUID(user_id),
            FileRecord.is_active == True
        ).first()
        
        if not file_record:
            return False
        
        try:
            # Delete from S3
            await self._delete_from_s3(file_record.s3_key)
            
            # Delete thumbnails
            if file_record.thumbnail_urls:
                import json
                thumbnail_urls = json.loads(file_record.thumbnail_urls)
                for thumbnail_key in thumbnail_urls.values():
                    # Extract S3 key from URL
                    s3_key = thumbnail_key.split(f"{self.s3_bucket}/")[-1]
                    await self._delete_from_s3(s3_key)
            
            # Mark as inactive in database
            file_record.is_active = False
            file_record.updated_at = datetime.utcnow()
            self.db.commit()
            
            return True
            
        except Exception as e:
            print(f"Error deleting file {file_id}: {str(e)}")
            return False

    async def get_file_info(self, file_id: str, user_id: str) -> Optional[ImageUploadResponse]:
        """Get file information"""
        
        file_record = self.db.query(FileRecord).filter(
            FileRecord.file_id == file_id,
            FileRecord.user_id == uuid.UUID(user_id),
            FileRecord.is_active == True
        ).first()
        
        if not file_record:
            return None
        
        import json
        thumbnail_urls = json.loads(file_record.thumbnail_urls) if file_record.thumbnail_urls else {}
        
        return ImageUploadResponse(
            file_id=file_record.file_id,
            original_url=file_record.original_url,
            thumbnail_urls=thumbnail_urls,
            file_size=file_record.file_size,
            file_type=file_record.file_type,
            width=file_record.width,
            height=file_record.height,
            uploaded_at=file_record.created_at
        )

    async def get_user_files(
        self,
        user_id: str,
        folder: Optional[str] = None,
        limit: int = 20,
        offset: int = 0
    ) -> Tuple[List[ImageUploadResponse], int]:
        """Get user's files with pagination"""
        
        query = self.db.query(FileRecord).filter(
            FileRecord.user_id == uuid.UUID(user_id),
            FileRecord.is_active == True
        )
        
        if folder:
            query = query.filter(FileRecord.folder == folder)
        
        query = query.order_by(FileRecord.created_at.desc())
        
        total = query.count()
        file_records = query.offset(offset).limit(limit).all()
        
        files = []
        for record in file_records:
            import json
            thumbnail_urls = json.loads(record.thumbnail_urls) if record.thumbnail_urls else {}
            
            files.append(ImageUploadResponse(
                file_id=record.file_id,
                original_url=record.original_url,
                thumbnail_urls=thumbnail_urls,
                file_size=record.file_size,
                file_type=record.file_type,
                width=record.width,
                height=record.height,
                uploaded_at=record.created_at
            ))
        
        return files, total

    async def get_storage_usage(self, user_id: str) -> StorageUsageStats:
        """Get storage usage statistics for user"""
        
        from sqlalchemy import func
        
        # Get file statistics
        stats = self.db.query(
            func.count(FileRecord.id).label('total_files'),
            func.sum(FileRecord.file_size).label('total_size'),
            FileRecord.file_type
        ).filter(
            FileRecord.user_id == uuid.UUID(user_id),
            FileRecord.is_active == True
        ).group_by(FileRecord.file_type).all()
        
        total_files = sum(stat.total_files for stat in stats)
        total_size_bytes = sum(stat.total_size or 0 for stat in stats)
        total_size_mb = round(total_size_bytes / (1024 * 1024), 2)
        
        files_by_type = {stat.file_type: stat.total_files for stat in stats}
        size_by_type = {stat.file_type: stat.total_size or 0 for stat in stats}
        
        return StorageUsageStats(
            user_id=uuid.UUID(user_id),
            total_files=total_files,
            total_size_bytes=total_size_bytes,
            total_size_mb=total_size_mb,
            files_by_type=files_by_type,
            size_by_type=size_by_type,
            last_updated=datetime.utcnow()
        )

    # Private helper methods
    async def _validate_file(self, file: UploadFile) -> FileValidationResult:
        """Validate uploaded file"""
        
        # Check file size
        file_content = await file.read()
        file_size = len(file_content)
        await file.seek(0)  # Reset file pointer
        
        if file_size > self.MAX_FILE_SIZE:
            return FileValidationResult(
                is_valid=False,
                error_message=f"File size ({file_size} bytes) exceeds maximum allowed size ({self.MAX_FILE_SIZE} bytes)"
            )
        
        # Check file type using python-magic
        file_type = magic.from_buffer(file_content, mime=True)
        
        if file_type not in self.ALLOWED_IMAGE_TYPES:
            return FileValidationResult(
                is_valid=False,
                error_message=f"File type '{file_type}' not allowed. Allowed types: {list(self.ALLOWED_IMAGE_TYPES.keys())}"
            )
        
        return FileValidationResult(
            is_valid=True,
            file_type=file_type,
            file_size=file_size
        )

    async def _get_image_metadata(self, file_content: bytes, filename: str) -> ImageMetadata:
        """Extract image metadata"""
        
        try:
            with Image.open(io.BytesIO(file_content)) as img:
                width, height = img.size
                
                return ImageMetadata(
                    file_name=filename,
                    file_size=len(file_content),
                    file_type=img.format.lower() if img.format else 'unknown',
                    width=width,
                    height=height
                )
        except Exception:
            return ImageMetadata(
                file_name=filename,
                file_size=len(file_content),
                file_type='unknown'
            )

    async def _upload_to_s3(self, file_content: bytes, s3_key: str, content_type: str) -> str:
        """Upload file to S3"""
        
        try:
            self.s3_client.put_object(
                Bucket=self.s3_bucket,
                Key=s3_key,
                Body=file_content,
                ContentType=content_type,
                CacheControl='max-age=31536000'  # 1 year cache
            )
            
            # Generate URL
            url = f"https://{self.s3_bucket}.s3.amazonaws.com/{s3_key}"
            return url
            
        except ClientError as e:
            raise Exception(f"Failed to upload to S3: {str(e)}")

    async def _generate_and_upload_thumbnails(
        self,
        file_content: bytes,
        s3_folder: str,
        user_id: str,
        file_id: str,
        file_extension: str
    ) -> Dict[str, str]:
        """Generate and upload thumbnails"""
        
        import io
        thumbnail_urls = {}
        
        try:
            with Image.open(io.BytesIO(file_content)) as img:
                # Convert to RGB if necessary
                if img.mode in ('RGBA', 'LA', 'P'):
                    img = img.convert('RGB')
                
                for size_name, config in self.THUMBNAIL_CONFIGS.items():
                    # Create thumbnail
                    thumbnail = img.copy()
                    thumbnail = ImageOps.fit(
                        thumbnail,
                        (config.width, config.height),
                        Image.Resampling.LANCZOS
                    )
                    
                    # Save thumbnail to bytes
                    thumbnail_io = io.BytesIO()
                    thumbnail.save(
                        thumbnail_io,
                        format='JPEG',
                        quality=config.quality,
                        optimize=True
                    )
                    thumbnail_content = thumbnail_io.getvalue()
                    
                    # Upload thumbnail to S3
                    thumbnail_key = f"{s3_folder}/{user_id}/thumbnails/{file_id}_{size_name}.jpg"
                    thumbnail_url = await self._upload_to_s3(
                        thumbnail_content, thumbnail_key, 'image/jpeg'
                    )
                    
                    thumbnail_urls[size_name] = thumbnail_url
                    
        except Exception as e:
            print(f"Error generating thumbnails: {str(e)}")
            # Continue without thumbnails if generation fails
        
        return thumbnail_urls

    async def _delete_from_s3(self, s3_key: str) -> None:
        """Delete file from S3"""
        
        try:
            self.s3_client.delete_object(Bucket=self.s3_bucket, Key=s3_key)
        except ClientError as e:
            print(f"Error deleting from S3: {str(e)}")

    async def _cleanup_failed_upload(self, s3_key: str, thumbnail_urls: Dict[str, str]) -> None:
        """Cleanup files after failed upload"""
        
        try:
            # Delete original file
            await self._delete_from_s3(s3_key)
            
            # Delete thumbnails
            for thumbnail_url in thumbnail_urls.values():
                thumbnail_key = thumbnail_url.split(f"{self.s3_bucket}/")[-1]
                await self._delete_from_s3(thumbnail_key)
                
        except Exception as e:
            print(f"Error during cleanup: {str(e)}")


# Import io module at the top
import io