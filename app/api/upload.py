"""
File upload and media management API endpoints
"""
import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.services.file_upload_service import FileUploadService
from app.schemas.upload import (
    ImageUploadResponse,
    BulkUploadResponse,
    FileCleanupResult,
    StorageUsageStats,
    FileSearchResponse,
    BulkDeleteRequest
)

router = APIRouter(prefix="/upload", tags=["File Upload & Media"])


def get_file_upload_service(db: Session = Depends(get_db)) -> FileUploadService:
    """Get file upload service instance"""
    return FileUploadService(
        db=db,
        aws_access_key=os.getenv('AWS_ACCESS_KEY_ID'),
        aws_secret_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
        s3_bucket=os.getenv('S3_BUCKET_NAME'),
        s3_region=os.getenv('AWS_REGION', 'us-east-1')
    )


# Single Image Upload Endpoints
@router.post("/meal-image", response_model=ImageUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_meal_image(
    file: UploadFile = File(..., description="Image file to upload"),
    description: Optional[str] = Form(None, max_length=500, description="Optional image description"),
    tags: Optional[str] = Form(None, description="Comma-separated tags"),
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Upload a meal photo
    
    - **file**: Image file (JPEG, PNG, WebP, max 5MB)
    - **description**: Optional description of the meal
    - **tags**: Optional comma-separated tags
    
    Returns uploaded image URLs including thumbnails (150x150, 300x300, 600x600)
    """
    try:
        tag_list = [tag.strip() for tag in tags.split(',')] if tags else None
        
        result = await upload_service.upload_image(
            file=file,
            user_id=str(current_user.id),
            folder="meal",
            description=description,
            tags=tag_list
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload meal image: {str(e)}"
        )


@router.post("/workout-images", response_model=BulkUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_workout_images(
    files: List[UploadFile] = File(..., description="Image files to upload (max 4 files)"),
    descriptions: Optional[str] = Form(None, description="Pipe-separated descriptions for each image"),
    tags: Optional[str] = Form(None, description="Pipe-separated tag lists (comma-separated tags per image)"),
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Upload workout photos (up to 4 images)
    
    - **files**: Image files (JPEG, PNG, WebP, max 5MB each)
    - **descriptions**: Optional pipe-separated descriptions
    - **tags**: Optional pipe-separated tag lists
    
    Returns bulk upload results with successful and failed uploads
    """
    if len(files) > 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 4 images allowed per workout"
        )
    
    try:
        # Parse descriptions and tags
        description_list = descriptions.split('|') if descriptions else None
        tag_lists = []
        if tags:
            for tag_group in tags.split('|'):
                tag_lists.append([tag.strip() for tag in tag_group.split(',') if tag.strip()])
        
        result = await upload_service.upload_multiple_images(
            files=files,
            user_id=str(current_user.id),
            folder="workout",
            descriptions=description_list,
            tags=tag_lists if tag_lists else None
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload workout images: {str(e)}"
        )


@router.post("/avatar", response_model=ImageUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_avatar(
    file: UploadFile = File(..., description="Avatar image file"),
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Upload profile avatar
    
    - **file**: Avatar image file (JPEG, PNG, WebP, max 5MB)
    
    Returns uploaded avatar URLs including thumbnails
    """
    try:
        result = await upload_service.upload_image(
            file=file,
            user_id=str(current_user.id),
            folder="avatar",
            description="Profile avatar"
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload avatar: {str(e)}"
        )


@router.post("/challenge-image", response_model=ImageUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_challenge_image(
    file: UploadFile = File(..., description="Challenge image file"),
    description: Optional[str] = Form(None, max_length=500, description="Challenge image description"),
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Upload challenge image
    
    - **file**: Challenge image file (JPEG, PNG, WebP, max 5MB)
    - **description**: Optional description of the challenge image
    
    Returns uploaded image URLs including thumbnails
    """
    try:
        result = await upload_service.upload_image(
            file=file,
            user_id=str(current_user.id),
            folder="challenge",
            description=description
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload challenge image: {str(e)}"
        )


# File Management Endpoints
@router.get("/files", response_model=FileSearchResponse)
async def get_user_files(
    folder: Optional[str] = Query(None, description="Filter by folder (meal, workout, avatar, challenge)"),
    limit: int = Query(20, ge=1, le=100, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results offset"),
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Get user's uploaded files
    
    - **folder**: Filter by specific folder type
    - **limit**: Maximum number of results (1-100)
    - **offset**: Number of results to skip
    
    Returns paginated list of user's uploaded files
    """
    try:
        files, total = await upload_service.get_user_files(
            user_id=str(current_user.id),
            folder=folder,
            limit=limit,
            offset=offset
        )
        
        from app.schemas.upload import FileSearchRequest
        search_params = FileSearchRequest(
            folder=folder,
            limit=limit,
            offset=offset
        )
        
        return FileSearchResponse(
            files=files,
            total=total,
            has_more=offset + len(files) < total,
            search_params=search_params
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve files: {str(e)}"
        )


@router.get("/files/{file_id}", response_model=ImageUploadResponse)
async def get_file_info(
    file_id: str,
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Get specific file information
    
    - **file_id**: Unique file identifier
    
    Returns detailed file information including all URLs
    """
    try:
        file_info = await upload_service.get_file_info(file_id, str(current_user.id))
        
        if not file_info:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found"
            )
        
        return file_info
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve file info: {str(e)}"
        )


@router.delete("/files/{file_id}")
async def delete_file(
    file_id: str,
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a file and its thumbnails
    
    - **file_id**: Unique file identifier
    
    Removes file from storage and marks as inactive in database
    """
    try:
        success = await upload_service.delete_file(file_id, str(current_user.id))
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found or already deleted"
            )
        
        return {"message": "File deleted successfully", "file_id": file_id}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete file: {str(e)}"
        )


@router.post("/files/bulk-delete")
async def bulk_delete_files(
    delete_request: BulkDeleteRequest,
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Delete multiple files
    
    - **file_ids**: List of file IDs to delete (max 50)
    - **force_delete**: Force delete even if referenced by other records
    
    Returns summary of deletion results
    """
    try:
        deleted_files = []
        failed_deletions = []
        
        for file_id in delete_request.file_ids:
            success = await upload_service.delete_file(file_id, str(current_user.id))
            
            if success:
                deleted_files.append(file_id)
            else:
                failed_deletions.append({
                    "file_id": file_id,
                    "error": "File not found or already deleted"
                })
        
        return FileCleanupResult(
            deleted_files=deleted_files,
            failed_deletions=failed_deletions,
            total_deleted=len(deleted_files),
            total_failed=len(failed_deletions)
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete files: {str(e)}"
        )


# Storage Management Endpoints
@router.get("/storage/usage", response_model=StorageUsageStats)
async def get_storage_usage(
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Get storage usage statistics
    
    Returns detailed storage usage information including:
    - Total files and storage used
    - Breakdown by file type
    - Storage limits and recommendations
    """
    try:
        usage_stats = await upload_service.get_storage_usage(str(current_user.id))
        return usage_stats
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve storage usage: {str(e)}"
        )


@router.post("/storage/cleanup")
async def cleanup_unused_files(
    days_old: int = Query(30, ge=1, le=365, description="Delete files older than X days"),
    dry_run: bool = Query(True, description="Preview cleanup without actually deleting"),
    upload_service: FileUploadService = Depends(get_file_upload_service),
    current_user: User = Depends(get_current_user)
):
    """
    Cleanup unused or old files
    
    - **days_old**: Delete files older than specified days (1-365)
    - **dry_run**: Preview cleanup without actually deleting files
    
    Returns summary of files that would be or were deleted
    """
    try:
        # This would implement cleanup logic
        # For now, return a placeholder response
        
        return {
            "message": "Cleanup feature not yet implemented",
            "dry_run": dry_run,
            "days_old": days_old,
            "files_to_delete": 0,
            "storage_to_free": "0 MB"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to cleanup files: {str(e)}"
        )


# Utility Endpoints
@router.get("/config")
async def get_upload_config():
    """
    Get upload configuration and limits
    
    Returns current upload limits, allowed file types, and folder configurations
    """
    return {
        "max_file_size_mb": FileUploadService.MAX_FILE_SIZE / (1024 * 1024),
        "allowed_file_types": list(FileUploadService.ALLOWED_IMAGE_TYPES.keys()),
        "allowed_folders": list(FileUploadService.ALLOWED_FOLDERS.keys()),
        "thumbnail_sizes": {
            name: {"width": config.width, "height": config.height}
            for name, config in FileUploadService.THUMBNAIL_CONFIGS.items()
        },
        "max_workout_images": 4,
        "supported_formats": {
            "JPEG": [".jpg", ".jpeg"],
            "PNG": [".png"],
            "WebP": [".webp"]
        }
    }