"""
File upload Pydantic schemas
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from uuid import UUID


class ImageUploadResponse(BaseModel):
    """Response for successful image upload"""
    file_id: str = Field(..., description="Unique file identifier")
    original_url: str = Field(..., description="URL to original image")
    thumbnail_urls: Dict[str, str] = Field(..., description="URLs to generated thumbnails")
    file_size: int = Field(..., description="File size in bytes")
    file_type: str = Field(..., description="MIME type of the file")
    width: Optional[int] = Field(None, description="Image width in pixels")
    height: Optional[int] = Field(None, description="Image height in pixels")
    uploaded_at: datetime = Field(..., description="Upload timestamp")


class ImageMetadata(BaseModel):
    """Image metadata information"""
    file_name: str
    file_size: int
    file_type: str
    width: Optional[int] = None
    height: Optional[int] = None
    created_at: Optional[datetime] = None


class UploadError(BaseModel):
    """Upload error response"""
    error: str = Field(..., description="Error message")
    error_code: str = Field(..., description="Error code")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")


class FileValidationResult(BaseModel):
    """File validation result"""
    is_valid: bool
    error_message: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None


class ThumbnailConfig(BaseModel):
    """Thumbnail generation configuration"""
    size: str = Field(..., description="Thumbnail size identifier (e.g., 'small', 'medium')")
    width: int = Field(..., ge=50, le=1000, description="Thumbnail width")
    height: int = Field(..., ge=50, le=1000, description="Thumbnail height")
    quality: int = Field(85, ge=1, le=100, description="JPEG quality (1-100)")


class BulkUploadResponse(BaseModel):
    """Response for bulk upload operations"""
    successful_uploads: List[ImageUploadResponse] = Field(..., description="Successfully uploaded files")
    failed_uploads: List[Dict[str, Any]] = Field(..., description="Failed uploads with error details")
    total_files: int = Field(..., description="Total number of files processed")
    success_count: int = Field(..., description="Number of successful uploads")
    failure_count: int = Field(..., description="Number of failed uploads")


class FileCleanupResult(BaseModel):
    """Result of file cleanup operation"""
    deleted_files: List[str] = Field(..., description="List of deleted file IDs")
    failed_deletions: List[Dict[str, str]] = Field(..., description="Files that failed to delete")
    total_deleted: int = Field(..., description="Total number of files deleted")
    total_failed: int = Field(..., description="Total number of deletion failures")


class StorageUsageStats(BaseModel):
    """Storage usage statistics"""
    user_id: UUID
    total_files: int = Field(..., description="Total number of files")
    total_size_bytes: int = Field(..., description="Total storage used in bytes")
    total_size_mb: float = Field(..., description="Total storage used in MB")
    files_by_type: Dict[str, int] = Field(..., description="File count by type")
    size_by_type: Dict[str, int] = Field(..., description="Storage used by type in bytes")
    last_updated: datetime = Field(..., description="Last update timestamp")


# Request schemas
class ImageUploadRequest(BaseModel):
    """Request for image upload with metadata"""
    folder: str = Field(..., description="Target folder (meal, workout, avatar, challenge)")
    description: Optional[str] = Field(None, max_length=500, description="Optional image description")
    tags: Optional[List[str]] = Field(None, max_items=10, description="Optional image tags")


class BulkDeleteRequest(BaseModel):
    """Request for bulk file deletion"""
    file_ids: List[str] = Field(..., min_items=1, max_items=50, description="List of file IDs to delete")
    force_delete: bool = Field(False, description="Force delete even if referenced by other records")


class FileSearchRequest(BaseModel):
    """Request for file search"""
    folder: Optional[str] = Field(None, description="Filter by folder")
    file_type: Optional[str] = Field(None, description="Filter by file type")
    tags: Optional[List[str]] = Field(None, description="Filter by tags")
    date_from: Optional[datetime] = Field(None, description="Filter from date")
    date_to: Optional[datetime] = Field(None, description="Filter to date")
    limit: int = Field(20, ge=1, le=100, description="Maximum results")
    offset: int = Field(0, ge=0, description="Results offset")


class FileSearchResponse(BaseModel):
    """Response for file search"""
    files: List[ImageUploadResponse] = Field(..., description="Found files")
    total: int = Field(..., description="Total matching files")
    has_more: bool = Field(..., description="Whether more results are available")
    search_params: FileSearchRequest = Field(..., description="Search parameters used")